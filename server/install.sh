#!/bin/bash
# Установка сервера обновлений DynoBench на сервер FineCRM (запуск от root из папки server/).
# Веб-сервер не ставим: файлы кладутся в уже работающую раздачу FineCRM
#   /root/repairshop/deploy/downloads/dynobench  →  https://finecrm.ru/download/dynobench/
# FineCRM не перезапускается и не меняется; папки нет в git, обновления FineCRM её не трогают.
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "!! Запустите от root: sudo bash $0"; exit 1; }
grep -qs '^GH_TOKEN=.' /etc/dynobench/sync.env || { echo "!! Сначала создайте /etc/dynobench/sync.env с токеном (см. инструкцию)"; exit 1; }
set -a; . /etc/dynobench/sync.env; set +a
WWW=${WWW:-/root/repairshop/deploy/downloads/dynobench}
BASE_URL=${BASE_URL:-https://finecrm.ru/download/dynobench}
[ -d "$(dirname "$WWW")" ] || { echo "!! Нет папки $(dirname "$WWW") — раздача FineCRM не там, сообщите Claude"; exit 1; }
command -v git >/dev/null && command -v python3 >/dev/null && command -v flock >/dev/null \
  || { apt-get update -q && apt-get install -y -q git python3 util-linux; }
install -m 755 dynobench-sync.sh /usr/local/bin/dynobench-sync
install -D -m 644 publish_site.py /usr/local/lib/dynobench/publish_site.py
install -m 644 dynobench-sync.service dynobench-sync.timer /etc/systemd/system/
mkdir -p "$WWW"
systemctl daemon-reload
systemctl enable --now dynobench-sync.timer
echo "== Публикую версию (склейка и проверка ≈1,7 ГБ, пару минут)…"
systemctl start dynobench-sync.service || { journalctl -u dynobench-sync -n 20 --no-pager; exit 1; }
journalctl -u dynobench-sync -n 3 --no-pager -o cat
echo "== Проверка: $BASE_URL/latest.json"
curl -fsS "$BASE_URL/latest.json" | head -c 300 && echo && echo "== Готово: $BASE_URL/" \
  || echo "!! Сайт не отдаёт latest.json — пришлите Claude вывод: ls -la $WWW"
