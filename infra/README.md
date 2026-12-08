# Инфраструктура

Всё, что нужно, чтобы запустить Unison целиком: Compose-файлы лежат в корне репозитория, здесь конфигурации сервисов и скрипты.

## Состав

| Что | Где |
| --- | --- |
| Генерация ключей вне репозитория | `configure.py` |
| Проверка работающего стека | `smoke.py` |
| Резервная копия и восстановление PostgreSQL и аудио | `backup.py` |
| Расписание резервных копий (systemd) | `systemd/` |
| Учебное восстановление копии в отдельный проект | `restore-drill.sh`, `compose.drill.yaml` |
| Nginx: статика, прокси API, WebSocket и S3, заголовки безопасности | `nginx/` |
| Prometheus, правила оповещений, Grafana | `monitoring/` |
| MinIO из закреплённого исходного релиза | `minio/` |
| Профиль seccomp для транскодера | `transcoder/seccomp.json` |

Compose-файлы в корне: `compose.yaml` (сервисы), `compose.app.yaml` (фронтенд и Nginx), `compose.test.yaml` (порты на localhost для проверок), `compose.production.yaml` (HTTPS), `compose.load.yaml` (нагрузка).

## Запуск локально

```bash
python3 infra/configure.py --output ../unison-runtime/docker
docker compose --env-file ../unison-runtime/docker/compose.env \
  -p unison -f compose.yaml -f compose.app.yaml up --build -d --wait
python3 infra/smoke.py --grafana-password-file ../unison-runtime/docker/grafana.password
```

Приложение на http://localhost:8080, Grafana на :3000 (пароль в `grafana.password`), Prometheus на :9090; все порты только на `127.0.0.1`. Открывайте приложение именно по `APP_ORIGIN`: он участвует в проверках CSRF и WebSocket. Первый запуск дольше: MinIO собирается из исходников. `compose.test.yaml` нужен только CI: он поднимает лимиты запросов для тестов.

## Деплой на сервер

Нужны VPS с Docker Compose 2.24.4+, домен, настроенный на сервер, открытые 80/443 и SSH. Обычный статический хостинг не подойдёт: нужны PostgreSQL и обработчик аудио. Начните с 4 CPU, 8 ГБ RAM и запаса диска под аудио и резервные копии.

1. Склонируйте репозиторий на сервер и создайте ключи вне checkout:
   ```bash
   python3 infra/configure.py --output /srv/unison-runtime --origin https://music.example.com
   ```
2. Положите **настоящие файлы** (не символические ссылки) сертификата и ключа с правами `600` и настройте автопродление:
   `/srv/unison-runtime/tls/fullchain.pem`, `/srv/unison-runtime/tls/privkey.pem`. После продления обновите файлы и выполните `docker compose ... exec frontend nginx -s reload`.
3. Проверьте конфигурацию и запустите:
   ```bash
   docker compose --env-file /srv/unison-runtime/compose.env -p unison \
     -f compose.yaml -f compose.app.yaml -f compose.production.yaml config --quiet
   docker compose --env-file /srv/unison-runtime/compose.env -p unison \
     -f compose.yaml -f compose.app.yaml -f compose.production.yaml up --build -d --wait
   curl --fail https://music.example.com/health/ready
   ```
4. Проверьте на двух независимых устройствах по HTTPS: вход по ссылке, общий пуск, загрузку файла.

Alertmanager тоже на loopback: `ssh -L 9093:127.0.0.1:9093 user@server`. Серверный `compose.production.yaml` закрывает наружные порты PostgreSQL, Redis, MinIO, API и Prometheus; Nginx публикует только 80 и 443 и перенаправляет HTTP на HTTPS. Grafana остаётся на loopback: `ssh -L 3000:127.0.0.1:3000 user@server`. Порт API нельзя публиковать отдельно: он доверяет заголовкам прокси внутри Docker-сети. Один процесс API держит состояние комнат, поэтому масштабировать его репликами нельзя.

**Обновление одной командой.** На сервере:
```bash
cd /srv/unison && ./infra/deploy.sh          # подтянуть текущую ветку и раскатить
./infra/deploy.sh main                       # или переключиться на ветку, тег или коммит
```
Скрипт делает `git pull --ff-only` (на ветке; при ошибке деплой прерывается, продолжить с текущим кодом можно только флагом `--allow-pull-failure`), проверяет конфигурацию, пересобирает и запускает сервисы с теми же ключами и проверяет `/health/ready`. Миграции идут до запуска API, будет короткий перерыв. Данные и ключи лежат вне репозитория и не затрагиваются. Откат: `./infra/deploy.sh <прежний-коммит>` (если схема БД совместима). Не используйте `down -v`: он удаляет данные.

**Требования к хосту Linux.** Песочница транскодера (bubblewrap) создаёт пользовательские пространства имён. На Ubuntu 24.04 и новее включите их один раз: `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0` и добавьте строку `kernel.apparmor_restrict_unprivileged_userns=0` в `/etc/sysctl.d/99-unison.conf`. Иначе загрузка файлов будет падать с ошибкой обработки (`PROCESSING_UNAVAILABLE`). Для контейнера транскодера уже отключён AppArmor-профиль `docker-default`, остальные ограничения (seccomp, без сети, без привилегий) остаются.

**Резервная копия и восстановление:**
```bash
python3 infra/backup.py --env-file /srv/unison-runtime/compose.env --project unison --production backup /srv/unison-backups/2026-10-15
python3 infra/backup.py --env-file /srv/unison-runtime/compose.env --project unison-restored --production restore /srv/unison-backups/2026-10-15
```
Копия коротко останавливает приложение, сохраняет PostgreSQL и том аудио с контрольными суммами. После успешной копии `backup.py` пишет метрику `unison_backup_last_success_timestamp_seconds` в `METRICS_TEXTFILE_DIR` (читает node-exporter) и удаляет старые наборы рядом с новым, оставляя `--keep N` (по умолчанию 7; `0` отключает; удаляются только соседние каталоги с `manifest.json` формата 1, символические ссылки не трогаются). Восстанавливайте только в новый проект с прежними ключами; скрипт откажется перезаписывать непустые данные. Папку `/srv/unison-runtime` храните отдельно и защищённо: без ключей сессий и приглашений копия БД не поможет.

**Расписание копий (раз в сутки, 04:30 по времени сервера).** Проверьте пути в `infra/systemd/unison-backup.service` (чекаут `/srv/unison`, ключи `/srv/unison-runtime`, копии `/srv/unison-backups`) и установите:
```bash
sudo cp infra/systemd/unison-backup.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now unison-backup.timer
systemctl list-timers unison-backup.timer      # следующий запуск
sudo systemctl start unison-backup.service     # пробный запуск сейчас
journalctl -u unison-backup.service -n 50
```
Таймер с `Persistent=true` догоняет пропущенный запуск после перезагрузки, `RandomizedDelaySec=5min` слегка разносит время. Алерт `BackupStale` срабатывает, если успешной копии не было более 26 часов. Копии лежат на том же сервере: периодически выгружайте `/srv/unison-backups` и `/srv/unison-runtime` на другую машину.

**Учебное восстановление (restore drill).** Раз в месяц и после изменений схемы:
```bash
./infra/restore-drill.sh /srv/unison-backups
```
Скрипт берёт последнюю копию, восстанавливает её в проект `unison-drill-<время>` (свои тома, без публикации портов), поднимает API, ждёт `/health/ready`, печатает число строк по таблицам и файлов аудио, выводит время этапов и оценку RTO и удаляет проект drill (`down -v` только для него). Основной проект и его тома не затрагиваются. Нужны ресурсы для второго экземпляра PostgreSQL, MinIO и API; на сервере с 4 ГБ RAM выполняйте в тихое время.

## Безопасность обработки аудио

Загруженный файл разбирает контейнер `transcoder`: без сети, под `bwrap`, с лимитами процессора, памяти, времени и размера результата и с профилем seccomp. Он видит только файл текущей задачи. Воркер и транскодер обмениваются файлами через ограниченный общий том, доступ к Docker socket не нужен.

## Мониторинг и журналы

- `/internal/metrics` отдаёт метрики Prometheus по ключу `METRICS_TOKEN` (без ключа выключен). Правила оповещений в `monitoring/alerts.yml`, дашборд Grafana в `monitoring/grafana/`.
- Метрики сервера (диск, память, доступность) отдаёт `node-exporter` (только чтение хоста). Алерты: `HostDown`, `HostDiskUsageHigh` (>85% 10 мин), `HostMemoryLow` (<10% доступно 10 мин), `BackupStale` (>26 ч), `BackupMetricMissing`.
- Алерты уходят в Alertmanager (`127.0.0.1:9093`, наружу не публикуется, Nginx отвечает 404). Без настройки Telegram он стартует с «чёрной дырой»: алерты видны в его интерфейсе, но никуда не отправляются.
- **Включить Telegram.** Создайте бота у @BotFather, узнайте chat id (напишите боту и откройте `https://api.telegram.org/bot<TOKEN>/getUpdates`). Токен кладите в файл, не в аргументы:
  ```bash
  install -m 600 /dev/null /root/tg.token && echo '<TOKEN>' > /root/tg.token
  # новый сервер:
  python3 infra/configure.py --output /srv/unison-runtime --origin https://music.example.com \
    --telegram-chat-id 123456789 --telegram-token-file /root/tg.token
  # уже настроенный сервер (существующие ключи не меняются, дописываются alertmanager/ и textfile/):
  python3 infra/configure.py --output /srv/unison-runtime --telegram-chat-id 123456789 --telegram-token-file /root/tg.token
  ./infra/deploy.sh
  shred -u /root/tg.token
  ```
  Сервер без Telegram, развёрнутый до появления алертов: `python3 infra/configure.py --output /srv/unison-runtime --update-alerting` допишет только `ALERTMANAGER_CONFIG_DIR` и `METRICS_TEXTFILE_DIR`.
  Вместо `--telegram-token-file` можно задать переменную `TELEGRAM_BOT_TOKEN`. Токен лежит в `/srv/unison-runtime/alertmanager/telegram.token`. Проверка: `ssh -L 9093:127.0.0.1:9093 user@server`, затем http://localhost:9093 (или `amtool alert add test --alertmanager.url=http://localhost:9093`).
- Журналы приложения лежат в томе `logs-data` (`api.jsonl`, `worker.jsonl`): категории событий, случайный requestId и тип исключения. Имена, аудио и заголовки не пишутся. Файлы хранятся 7 дней.

## Если контейнеры не стартуют

- `password authentication failed for user "unison"` у `migrate`: том PostgreSQL помнит пароль первого запуска, а `configure.py` каждый раз создаёт новый. Используйте один и тот же `compose.env` или удалите тома (`docker compose -p <проект> down -v` сотрёт данные комнат).
- Порты 8080, 5432, 6379, 9000 должны быть свободны, Docker Desktop нужно ≥ 4 ГБ памяти: MinIO собирается из исходников.
