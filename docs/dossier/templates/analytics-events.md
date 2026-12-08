# Словарь событий аналитики

Раздел 10 чек-листа. **Реализовано 7 декабря 2026 года** (миграция `10ab15cd0007`, `backend/app/services/analytics.py`, `POST /api/v1/rooms/{id}/events`). Описание API — в `docs/03-API-WS.md`, хранение — в `docs/THIRD-PARTY.md`.

Выгрузка и воронка: `cd backend && UNISON_ENV_FILE=<env> uv run python -m scripts.analytics_export --out events.csv --days 30 --repeat-days 14`. После e2e 7 декабря в локальной базе было 297 событий 8 типов, персональных данных в выгрузке нет.

Отличия реализации от исходного плана: `pair_synced` и `session_repeat` вычисляются при выгрузке, а не пишутся отдельными событиями. `invite_copied` отправляется только для кнопки «Скопировать» — кнопок «Поделиться» и QR в интерфейсе нет. Повторы связываются только для ведущих с аккаунтом. Тестовые комнаты — те, чьё название начинается с `[test]`.

Набор событий. Источник правды — сервер, клиент присылает только то, что видит один он: разблокировку звука и фактический старт.

| Событие | Где пишется | Момент записи | Поля | Источник для сверки |
| --- | --- | --- | --- | --- |
| `room_created` | сервер, `POST /rooms` | после коммита транзакции | room_id, host_participant_id, is_test, build | таблица rooms |
| `invite_copied` | клиент → сервер | нажатие «Скопировать ссылку» / share | room_id, participant_id, channel (copy / share-sheet / qr) | — |
| `invite_opened` | сервер, preview приглашения | первый GET preview по invite | room_id, ua_family, is_inapp | access-логи nginx |
| `join_success` | сервер, join | участник создан | room_id, participant_id, waited_in_lobby | таблица participants |
| `join_failed` | сервер | отказ | room_id, code (ROOM_FULL, EXPIRED, …) | ответ API |
| `audio_unlocked` | клиент | успешный resume AudioContext / play после жеста | room_id, participant_id, engine (decoded / native), ua_family | — |
| `playback_started` | клиент | первый реальный прогресс позиции после play в ревизии N | room_id, participant_id, track_id, revision, ms_since_command | серверная ревизия |
| `pair_synced` | сервер, вычисляемое | у ≥2 участников есть `playback_started` с одной revision | room_id, revision, participants | производное |
| `reconnect_result` | клиент | после переподключения | room_id, participant_id, ok, duration_ms | лог WS |
| `upload_result` | сервер | завершение обработки | room_id, ok, code, duration_ms | таблица assets |
| `session_repeat` | сервер, вычисляемое | новая комната с тем же аккаунтом или устройством ведущего и тем же гостем | pair_key, days_since_first | производное |
| `payment_*` | платёжный провайдер | после вебхука | — | позже, когда появится оплата |

## Правила

- **Идентификатор сессии**: `room_id` и `participant_id`. Для повторов нужен стабильный `pair_key`. Гостевая cookie живёт 24 часа, поэтому повтор пары без аккаунта узнаётся только через ручную сверку с sessions.csv. Это ограничение пилота, его нужно указать в протоколе.
- **Тестовые события**: флаг `is_test` у комнаты, которая создана с адреса команды или с меткой в URL. Дополнительно ведётся список participant_id команды.
- **Персональные данные**: в событиях нет имён, email, названий файлов и токенов. Это требование `docs/01-PRODUCT.md:86`.
- **Проверка до набора**: на тестовой паре пройти весь путь и убедиться, что выгрузка даёт по одной строке на каждый шаг [воронки](funnel.csv).
