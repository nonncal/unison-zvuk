# Досье Unison

Рабочие материалы по чек-листу `UNISON_PROJECT_CHECKLIST.md` (шаблон «ТехноПитер 2026»). Собрано 7 декабря 2026 года по ветке `dev` (`753d6d4`).

| Файл | Что внутри |
| --- | --- |
| [CHECKLIST-STATUS.md](CHECKLIST-STATUS.md) | статус каждого пункта чек-листа: что есть, что сделать |
| [04-technology.md](04-technology.md) | раздел 4: функции и проверки, границы v1, схема синхронизации и сборки, замеры с условиями, TRL, блокеры пилота |
| [reconciliation.md](reconciliation.md) | сверка исходных материалов: демо, цифры, экономика, каталог, устаревшие документы |
| [09-team-code.md](09-team-code.md) | раздел 9: вклад по git, подтверждения, зависимости |
| `templates/` | шаблоны для полевой работы и расчётов (ниже) |

## Шаблоны

| Файл | Раздел чек-листа |
| --- | --- |
| evidence-registry.csv | реестр тезисов (заполнено 15) |
| interview-guide.md, interviews.csv, sessions.csv, funnel.csv, problem-table.csv | 2 — интервью, наблюдаемые сессии, воронка |
| role-map.md | 3 — компания-ориентир, карта ролей |
| protocols-tech.md, device-matrix.csv | 4 — акустика, нагрузка, демо, восстановление |
| alternatives.md | 6 |
| business-model.md | 7 — Canvas B2C/B2B, модель для организаторов, гипотезы |
| economics-model.xlsx (+ build_economics_model.py) | 8 — модель с формулами; жёлтые ячейки — входы |
| team-raci.csv | 9 |
| pilot-b2c.md, pilot-b2b-passport.md, analytics-events.md, risk-register.csv | 10 |
| catalog-registry.csv, data-map.md | каталог, права, данные |
| consultation-log.csv | вопросы экспертам |

CSV разделены точкой с запятой и открываются в Excel и Numbers. Модель пересобирается командой `python3 build_economics_model.py economics-model.xlsx` (нужен openpyxl).
