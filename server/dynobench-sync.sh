#!/bin/bash
# Сервер обновлений DynoBench: забрать ветку releases с GitHub (токен только на чтение), склеить части,
# сверить SHA-256 и опубликовать в раздачу FineCRM (https://finecrm.ru/download/dynobench/). Запускается таймером systemd раз в 10 минут.
set -euo pipefail
[ -f /etc/dynobench/sync.env ] && . /etc/dynobench/sync.env     # GH_TOKEN (обязательно), остальное — по желанию
: "${GH_TOKEN:?нет GH_TOKEN в /etc/dynobench/sync.env}"
REPO=${REPO:-airapetyanandreysergeevich-cmyk/Dynobench}
BRANCH=${BRANCH:-releases}
WWW=${WWW:-/root/repairshop/deploy/downloads/dynobench}
BASE_URL=${BASE_URL:-https://finecrm.ru/download/dynobench}
STATE=/var/lib/dynobench-sync
mkdir -p "$STATE" "$WWW"
exec 9>"$STATE/lock"
flock -n 9 || exit 0                 # прошлый запуск ещё качает — не мешаем
R="$STATE/repo"
[ -d "$R/.git" ] || git init -q "$R"
cd "$R"
# токен не попадает в командную строку процесса и в адрес: его отдаёт помощник учётных данных
export GH_TOKEN
git -c credential.helper='!f() { echo username=x-access-token; echo "password=$GH_TOKEN"; }; f' \
    fetch -q --depth 1 "${REPO_URL:-https://github.com/$REPO.git}" "$BRANCH"
git reset -q --hard FETCH_HEAD
git clean -qfdx
# публикатор берём из самой ветки: правки сервера доезжают вместе с версией (установленный — запасной)
PUB="$R/server/publish_site.py"; [ -f "$PUB" ] || PUB=/usr/local/lib/dynobench/publish_site.py
python3 "$PUB" "$R" "$WWW" "$BASE_URL"
