#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -e .env ] && [ -z "${POSTGRES_PASSWORD:-}" ]; then
  (umask 077; printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
fi
docker compose config --quiet
docker compose up -d --build
python3 -m scripts.smoke_test
docker compose ps -a
docker compose exec -T db psql -U postgres -d access -c 'SHOW server_version' -c '\dt'
docker compose exec -T app python --version
docker compose exec -T app id
docker compose exec -T app python -m scripts.create_schema
docker compose run --rm --no-deps -T -v "$PWD:/src:ro" -w /src app ruff check --no-cache .
docker compose run --rm --no-deps -T -v "$PWD/tests:/project/tests:ro" app python -m pytest -p no:cacheprovider -q
curl -fsS -o /dev/null -w 'Swagger UI HTTP %{http_code}\n' http://127.0.0.1:8000/docs
python3 - <<'PY'
from scripts.smoke_test import call, smoke
url = smoke()
for role, action, body in [('manager','approve',{}),('owner','owner_review',{'decision':'approved'}),('security','security_review',{'decision':'approved'}),('system','grant',{})]:
    call(url+'/actions/'+action,200,body,role)
item=call(url,200)
events=call(url+'/history',200)
assert item['status']=='granted' and len(events)==6
print('Маршрут:', [e['to_status'] for e in events])
import subprocess
subprocess.run(['docker','compose','restart','app'],check=True)
from urllib.request import urlopen
import time
for _ in range(40):
    try:
        with urlopen('http://127.0.0.1:8000/health',timeout=3) as response:
            if response.status == 200:
                break
    except OSError:
        time.sleep(1)
assert call(url,200)==item
print('После перезапуска приложения заявка сохранена')
PY
docker compose ps -a
