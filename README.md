# Управление доступом к ИС · вариант 12

[![CI](https://github.com/IlinGlebD/rgz12-access-management/actions/workflows/pipeline.yml/badge.svg?branch=main)](https://github.com/IlinGlebD/rgz12-access-management/actions/workflows/pipeline.yml)

Учебное REST API хранит заявки и журнал действий в PostgreSQL 16. Стек — Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, psycopg, pytest, Ruff, Docker Compose и GitHub Actions.

Сотрудник (employee) оформляет черновик. Руководитель (manager) согласует, отклоняет или возвращает его. После возврата обязательны edit и повторная отправка. Владелец ИС (owner) и служба ИБ (security) отвечают независимо. Первый ответ сохраняется даже при отказе. После двух согласий система (system) фиксирует выдачу. Она же имитирует таймер 48 ч у руководителя. Отмена доступна в черновике и при доработке.

[Процесс](docs/process.png) · [Модель состояний](docs/states.png) · [16 переходов](docs/transitions.md) · [Инструкция](Инструкция_по_запуску.md)

## Запуск

Нужны Docker с Compose v2 или новее, свободный порт 8000 и доступ к Docker Hub и PyPI. На macOS и Linux для полного сценария нужны также bash, python3, curl, openssl. В каталоге с compose.yaml выполните

```bash
bash scripts/check.sh
```

Сценарий при первом запуске создаёт локальный .env, собирает сервисы, создаёт учебные заявки, запускает Ruff и pytest, перезапускает app и проверяет сохранность заявки. Для запуска вручную задайте POSTGRES_PASSWORD в .env по образцу .env.example. У существующего тома сохраните исходный пароль.

```bash
docker compose up -d --build
docker compose ps -a
curl -fsS http://localhost:8000/health
docker compose run --rm --no-deps -T -v "$PWD/tests:/project/tests:ro" app python -m pytest -p no:cacheprovider -q
docker compose run --rm --no-deps -T -v "$PWD:/src:ro" -w /src app ruff check --no-cache .
```

[Swagger UI](http://localhost:8000/docs) доступен локально. Заголовки X-Actor и X-Role задаёт клиент. Приложение не проверяет личность и не меняет права реальных пользователей. Используйте демонстрационные данные в доверенной сети.

```bash
api=http://localhost:8000/api/v1/access-requests
curl -fsS "$api" -H 'X-Role: employee' -H 'X-Actor: Anna' -H 'Content-Type: application/json' -d '{"employee_name":"Анна","system_name":"CRM","access_level":"read","access_days":14,"justification":"Сверка отчёта"}'
curl -fsS "$api?status=draft&status=manager_review&limit=5"
docker compose down
```

## Структура

- app/main.py — HTTP, db.py и models.py — хранение, schemas.py — формы данных, states.py — правила, service.py — транзакции.
- scripts — создание схемы, smoke-тест и локальная проверка.
- tests — модульные проверки и интеграционные сценарии с отдельной схемой PostgreSQL для каждого теста.
- docs — редактируемые BPMN и PlantUML, PNG и таблица переходов.
- Dockerfile и compose.yaml — двухэтапная сборка и сервисы db, migrate, app.

## CI/CD и правила работы

В Settings → Secrets and variables → Actions нужен секрет POSTGRES_PASSWORD. Ветки обоих участников создаются в этом репозитории. При PR в main и push в main файл .github/workflows/pipeline.yml запускает lint, test и build параллельно. Две задачи используют кэш pip. После успешных проверок push в main запускает deploy на временном раннере с проверкой /health, созданием и отправкой заявки.

Правило для main предусматривает изменения через PR, обязательные lint, test и build, запрет принудительной отправки и удаления, включая администраторов. Статус запусков доступен по бейджу. Секреты и реальные данные в коммиты не включаются.

Для сравнения времени фиксируется Total duration каждого запуска PR.
