# Unison

Веб-приложение для совместного прослушивания музыки: создайте комнату, отправьте ссылку и слушайте один трек одновременно. Регистрация не нужна. Проект сделан для кейса «Слушаем вместе» хакатона «Время IT».

![Комната с текстом песни](.github/images/room.png)

![Комната с текстом песни](docs/screenshots/dark-room-desktop.png)

## Что умеет

- Комната до 10 человек, вход по ссылке-приглашению, при желании по одобрению ведущего.
- Общие пуск, пауза и перемотка; у каждого своя громкость.
- Комната стартует пустой: слушатели загружают свои файлы (MP3, WAV, M4A) с обложкой из тегов.
- Личный кабинет (`/account`): с аккаунтом загруженные песни сохраняются после закрытия комнаты, их можно добавить в любую новую комнату.
- Песня по ссылке (YouTube, SoundCloud, Bandcamp, VK и другие) или по поиску, текст подтягивается сам из LRCLIB.
- Общая очередь: песни переносятся перетаскиванием, повтор, перемешивание, предложения от слушателей.
- Текст песни в такт музыке (`.lrc`), обычный текст или текст из тегов файла; текущая строка бежит по буквам.
- Караоке-баттл: певцы поют куплеты по очереди, браузер оценивает пение по микрофону, комната голосует.
- Чат комнаты, оценки песен после прослушивания (звёзды, среднее видно всем), уведомления о входе и заявках, реакции, светлая и тёмная темы, установка как PWA на телефон.

## Как это устроено

| Часть | Технологии |
| --- | --- |
| Фронтенд | React, TypeScript, Redux Toolkit, RTK Query, React Router, Vite |
| Бэкенд | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, Celery |
| Данные | PostgreSQL, Redis, S3-совместимое хранилище (MinIO) |
| Аудио | FFmpeg в отдельном контейнере без сети |
| Инфраструктура | Docker Compose, Nginx, Prometheus, Grafana |

Состояние комнаты хранит сервер и раздаёт по WebSocket; браузеры сверяют часы с сервером и подстраивают воспроизведение. Подробнее в [архитектуре](docs/02-ARCHITECTURE.md).

## Быстрый старт

Нужны Docker Compose 2.24.4+ и Python 3.10+ (только для генерации ключей).

```bash
python3 infra/configure.py --output ../unison-runtime/docker
docker compose --env-file ../unison-runtime/docker/compose.env \
  -p unison -f compose.yaml -f compose.app.yaml up --build -d --wait
```

Приложение будет на http://localhost:8080. Ключи создаются один раз вне репозитория; не запускайте `configure.py` повторно с другим результатом для старых томов, иначе PostgreSQL не примет новый пароль. Подробности, HTTPS и резервные копии: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

Для разработки: бэкенд по [backend/README.md](backend/README.md), фронтенд по [frontend/README.md](frontend/README.md).

## Структура

| Папка | Что внутри |
| --- | --- |
| [`frontend/`](frontend/README.md) | клиент по Feature-Sliced Design, тесты и e2e |
| [`backend/`](backend/README.md) | API, воркер, миграции, каталог музыки, контракты |
| [`infra/`](infra/README.md) | Nginx, мониторинг, транскодер, скрипты запуска и резервного копирования |
| [`docs/`](docs/01-PRODUCT.md) | требования, архитектура, протокол, дизайн, отчёты |

## Документация

- Продукт и разработка: [требования](docs/01-PRODUCT.md), [архитектура](docs/02-ARCHITECTURE.md), [HTTP и WebSocket](docs/03-API-WS.md), [frontend flow](docs/04-FRONTEND-FLOW.md), [backend flow](docs/05-BACKEND-FLOW.md), [дизайн](docs/06-DESIGN.md), [истории](docs/07-EPICS-STORIES.md), [QA и выпуск](docs/08-QA-RELEASE.md).
- Реализация: [возможности и ограничения](docs/POST-MVP.md), [архитектура фронтенда](docs/FRONTEND-ARCHITECTURE.md), [текст песен](docs/KARAOKE.md), [Safari](docs/SAFARI-AUDIO-QA.md).
- Для хакатона: [аудит](docs/AUDIT.md), [замер синхронизации](docs/SYNC-BENCHMARK.md), [сценарий демо](docs/DEMO-SCRIPT.md), [текст защиты и вопросы жюри](docs/DEFENSE.md).
- Работа с кодом и коммиты: [CONTRIBUTING.md](CONTRIBUTING.md).

## Проверки

```bash
cd backend && uv run ruff check . && uv run mypy app tests && uv run pytest
cd frontend && npm run architecture:check && npm run lint && npm run test && npm run build
```

Те же проверки запускает GitHub Actions:

- `.github/workflows/checks.yml` (push и pull request в `main` и `dev`): backend (ruff, mypy, unit-тесты), backend-integration (PostgreSQL, Redis и MinIO через Compose, `pytest -m integration`), frontend (архитектура, контракты, lint, prettier, vitest, сборка);
- `.github/workflows/e2e.yml` (pull request в `main` и ручной запуск): полный Compose-стек с `compose.test.yaml` и `npm run test:e2e:api` в Chromium; при падении сохраняется артефакт `playwright-report`.


