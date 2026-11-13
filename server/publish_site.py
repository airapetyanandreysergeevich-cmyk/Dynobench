"""Публикация версий на сервере: части → файлы (с проверкой SHA-256) → latest.json и страница загрузки.
Новая версия становится видна программам только после того, как все её файлы сошлись по суммам."""
from __future__ import annotations

import hashlib
import html
import json
import os
import pathlib
import shutil
import sys
import time

KEEP = 3                                   # сколько последних версий хранить на сервере


def vkey(v):
    return tuple(int(x) for x in v.split("."))


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def assemble(src: pathlib.Path, man: dict, www: pathlib.Path) -> bool:
    ver = man["version"]
    target = www / ver
    if (target / ".ok").exists():
        return False
    tmp = www / f".tmp-{ver}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for f in man["files"]:
        h = hashlib.sha256()
        with open(tmp / f["name"], "wb") as out:
            for p in f["parts"]:
                data = (src / p).read_bytes()
                h.update(data)
                out.write(data)
        if h.hexdigest() != f["sha256"]:
            log(f"{ver}: {f['name']} — сумма не сошлась, версия не опубликована")
            shutil.rmtree(tmp, ignore_errors=True)
            return False
    (tmp / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(target, ignore_errors=True)
    os.replace(tmp, target)
    (target / ".ok").write_text("ok")
    log(f"{ver}: опубликована ({len(man['files'])} файлов)")
    return True


def fetch_packs(state: pathlib.Path) -> pathlib.Path | None:
    """Сцены (пакеты по 1+ ГБ) живут в отдельной ветке packs: она меняется редко и не перезаливается
    с каждой версией. Токен — тот же GH_TOKEN из окружения dynobench-sync.sh (в адрес не попадает)."""
    if not os.environ.get("GH_TOKEN"):
        return None
    repo = os.environ.get("REPO", "airapetyanandreysergeevich-cmyk/Dynobench")
    r = state / "packs-repo"
    import subprocess
    try:
        if not (r / ".git").exists():
            subprocess.run(["git", "init", "-q", str(r)], check=True)
        helper = '!f() { echo username=x-access-token; echo "password=$GH_TOKEN"; }; f'
        if subprocess.run(["git", "-c", f"credential.helper={helper}", "fetch", "-q", "--depth", "1",
                           os.environ.get("REPO_URL", f"https://github.com/{repo}.git"), "packs"],
                          cwd=r, capture_output=True, text=True, timeout=3600).returncode != 0:
            return None                                       # ветки ещё нет — без сцен
        subprocess.run(["git", "reset", "-q", "--hard", "FETCH_HEAD"], cwd=r, check=True)
        subprocess.run(["git", "clean", "-qfdx"], cwd=r, check=True)
        return r
    except (OSError, subprocess.SubprocessError) as e:
        log(f"сцены: ветка packs не забрана — {e}")
        return None


def assemble_pack(src: pathlib.Path, man: dict, www: pathlib.Path) -> bool:
    """packs/<id>-<версия>/ (части + manifest.json) → www/packs/<id>-<версия>.zip, после сверки SHA-256."""
    out = www / "packs"
    out.mkdir(parents=True, exist_ok=True)
    target = out / man["name"]
    ok = out / (man["name"] + ".ok")
    if ok.exists() and target.exists() and target.stat().st_size == man["size"]:
        return False
    tmp = out / (".tmp-" + man["name"])
    h = hashlib.sha256()
    with open(tmp, "wb") as f:
        for p in man["parts"]:
            data = (src / p).read_bytes()
            h.update(data)
            f.write(data)
    if h.hexdigest() != man["sha256"]:
        log(f"сцена {man['name']}: сумма не сошлась — не опубликована")
        tmp.unlink()
        return False
    os.replace(tmp, target)
    (out / (man["name"] + ".json")).write_text(json.dumps({k: v for k, v in man.items() if k != "parts"},
                                                          ensure_ascii=False), encoding="utf-8")
    ok.write_text("ok")
    log(f"сцена {man['name']}: опубликована")
    return True


def packs_list(www: pathlib.Path, base: str) -> list:
    """Опубликованные сцены: по одной (новейшей) на id; старые файлы удаляются."""
    out = www / "packs"
    best = {}
    for j in sorted(out.glob("*.zip.json")) if out.exists() else []:
        if not (out / (j.name[:-5] + ".ok")).exists():
            continue
        m = json.loads(j.read_text(encoding="utf-8"))
        if m["id"] not in best or m["version"] > best[m["id"]]["version"]:
            best[m["id"]] = m
    keep = {m["name"] for m in best.values()}
    for f in out.glob("*.zip") if out.exists() else []:
        if f.name not in keep:
            for x in (f, out / (f.name + ".json"), out / (f.name + ".ok")):
                x.unlink(missing_ok=True)
    return [{k: m[k] for k in ("id", "version", "title", "name", "size", "sha256") if k in m}
            | {"url": f"{base}/packs/{m['name']}"} for m in best.values()]


def write_atomic(path: pathlib.Path, text: str):
    t = path.with_suffix(path.suffix + ".tmp")
    t.write_text(text, encoding="utf-8")
    os.replace(t, path)


def site(www: pathlib.Path, base: str):
    vers = sorted((d.name for d in www.iterdir() if (d / ".ok").exists()), key=vkey, reverse=True)
    for old in vers[KEEP:]:
        shutil.rmtree(www / old, ignore_errors=True)
    if not vers:
        return
    man = json.loads((www / vers[0] / "manifest.json").read_text(encoding="utf-8"))
    packs = packs_list(www, base)
    latest = {"version": man["version"], "date": man.get("date"), "notes": man.get("notes", []),
              "files": [{k: f[k] for k in ("kind", "name", "size", "sha256")} | {"url": f"{base}/{man['version']}/{f['name']}"}
                        for f in man["files"]], "packs": packs}
    write_atomic(www / "latest.json", json.dumps(latest, ensure_ascii=False, indent=1))
    # на странице — только программа: образ флешки она скачивает сама (Настройки → Обновления)
    label = {"setup": "Программа для Windows"}
    rows = "".join(f'<li><a href="{html.escape(f["url"])}">{html.escape(label.get(f["kind"], f["name"]))}</a>'
                   f' <span>{html.escape(f["name"])} · {f["size"] / 1e6:.0f} МБ</span>'
                   f'<code>SHA-256 {f["sha256"]}</code></li>' for f in latest["files"] if f["kind"] in label)
    notes = "".join(f"<li>{html.escape(n)}</li>" for n in latest["notes"])
    write_atomic(www / "index.html", f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>DynoBench — скачать</title>
<style>body{{margin:0;background:#0f1216;color:#e6ebf0;font:15px/1.55 system-ui,sans-serif}}
main{{max-width:760px;margin:0 auto;padding:40px 18px}}h1{{margin:0 0 4px}}a{{color:#ffb27a}}
ul.f{{list-style:none;padding:0}}ul.f li{{background:#161b21;border:1px solid #2a333d;border-radius:12px;padding:14px 16px;margin:10px 0}}
ul.f a{{font-weight:600;font-size:17px}}span{{color:#8a97a5;margin-left:8px}}code{{display:block;color:#8a97a5;font-size:11.5px;word-break:break-all;margin-top:6px}}</style>
<main><h1>DynoBench {html.escape(latest["version"])}</h1>
<p style="color:#8a97a5">Диагностика компьютеров в мастерской: загрузочная флешка-стенд и программа для Windows. Бесплатно.
Установленная программа обновляется сама и сама скачивает образ флешки.</p>
<ul class="f">{rows}</ul>{f"<h3>Что нового</h3><ul>{notes}</ul>" if notes else ""}
</main></html>""")


def main():
    src, www, base = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3].rstrip("/")
    www.mkdir(parents=True, exist_ok=True)
    for m in sorted(src.glob("*/manifest.json")):
        try:
            assemble(m.parent, json.loads(m.read_text(encoding="utf-8")), www)
        except Exception as e:
            log(f"{m.parent.name}: ошибка — {e}")
    pk = fetch_packs(pathlib.Path(os.environ.get("STATE", "/var/lib/dynobench-sync")))
    if pk:
        for m in sorted(pk.glob("*/manifest.json")):
            try:
                assemble_pack(m.parent, json.loads(m.read_text(encoding="utf-8")), www)
            except Exception as e:
                log(f"сцена {m.parent.name}: ошибка — {e}")
    site(www, base)


if __name__ == "__main__":
    main()
