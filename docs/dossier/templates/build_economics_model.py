"""Build docs/dossier/templates/economics-model.xlsx with live formulas."""
import sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter

out = sys.argv[1]
wb = Workbook()
BOLD = Font(bold=True)
INPUT = PatternFill("solid", fgColor="FFF4CC")
HEAD = PatternFill("solid", fgColor="DDE7F0")


def header(ws, row, values, widths=None):
    for i, v in enumerate(values, 1):
        c = ws.cell(row=row, column=i, value=v)
        c.font = BOLD
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="top")
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w


def name(ws, ref, nm):
    wb.defined_names[nm] = DefinedName(nm, attr_text=f"'{ws.title}'!{ref}")


# ---------------------------------------------------------------- Исходные
ws = wb.active
ws.title = "Исходные"
ws["A1"] = "Исходные данные. Жёлтые ячейки — входы. Статус: Д — допущение, И — измерено, П — от партнёра, С — счёт."
ws["A1"].font = BOLD
header(ws, 3, ["Переменная", "Значение", "Ед.", "Период", "Источник", "Статус", "Имя в формулах"],
       [46, 12, 12, 10, 52, 8, 18])
inputs = [
    # (label, value, unit, period, source, status, defined name)
    ("Выбранный сценарий (1 — пессим., 2 — базовый, 3 — оптим.)", 2, "", "", "лист «Сценарии»", "", "scenario"),
    ("— Постоянные расходы —", None, "", "", "", "", None),
    ("VPS", 3000, "₽", "мес", "Unison_B2B.pptx, слайд 7; заменить счётом (ECONOMICS.md:9)", "Д", "vps"),
    ("Домен (доля проекта)", 1000 / 12, "₽", "мес", "Unison_B2B.pptx: «домен 1 000 ₽», считаем в год", "Д", "domain"),
    ("Диск и резервные копии сверх тарифа", 0, "₽", "мес", "ECONOMICS.md:11 — не заполнено", "Д", "backup"),
    ("Поддержка и прочие регулярные", 0, "₽", "мес", "", "Д", "other_fixed"),
    ("Постоянные расходы из ранней защиты (для сравнения)", 6000, "₽", "мес", "ECONOMICS.md:49, DEFENSE.md:243", "Д", "fixed_legacy"),
    ("— B2C: цена и переменные —", None, "", "", "", "", None),
    ("Комиссия платёжного провайдера", 0.03, "доля", "", "ECONOMICS.md:49", "Д", "fee"),
    ("Переменные расходы на платящего (кроме комнат)", 25, "₽", "мес", "ECONOMICS.md:49, состав не расписан", "Д", "var_payer"),
    ("Стоимость привлечения ведущего (CAC)", 0, "₽", "", "", "Д", "cac"),
    ("Комнат в месяц на активного платящего", 8, "шт.", "мес", "", "Д", "rooms_payer"),
    ("Комнат на бесплатного ведущего (за всё время)", 2, "шт.", "", "", "Д", "rooms_free"),
    ("Деньги на старте", 0, "₽", "", "", "Д", "cash0"),
    ("— Себестоимость комнаты —", None, "", "", "", "", None),
    ("Слушателей в комнате", 4, "чел.", "", "ECONOMICS.md:34", "Д", "listeners"),
    ("Полных прослушиваний на слушателя", 8, "шт.", "", "ECONOMICS.md:34", "Д", "plays"),
    ("Битрейт выдачи", 256, "кбит/с", "", "transcoder.py:340 (-b:a 256k)", "И", "kbps"),
    ("Средняя длительность трека", 210, "с", "", "ECONOMICS.md:30 (3:30)", "Д", "track_sec"),
    ("Доля трафика, оплачиваемая сверх пакета", 1, "доля", "", "если трафик в тарифе — 0", "Д", "billable"),
    ("Цена трафика сверх пакета", 2, "₽/ГБ", "", "ECONOMICS.md:36 «условных 2 ₽/ГБ»", "Д", "gb_price"),
    ("Объём загрузки (WAV + MP3)", 44, "МБ", "", "ECONOMICS.md:37", "Д", "upload_mb"),
    ("Загрузок на комнату", 1, "шт.", "", "ECONOMICS.md:34", "Д", "uploads"),
    ("Цена хранения", 3, "₽/ГБ·мес", "", "ECONOMICS.md:37 «условных»", "Д", "store_price"),
    ("Дней хранения после закрытия", 1, "дн.", "", "cleanup.py — 24 ч после закрытия", "И", "store_days"),
    ("Запросов к ИИ-диджею на комнату", 2, "шт.", "", "ECONOMICS.md:34", "Д", "dj_req"),
    ("Входных токенов на запрос", 1400, "ток.", "", "ECONOMICS.md:22", "Д", "tok_in"),
    ("Выходных токенов на запрос", 400, "ток.", "", "ECONOMICS.md:22", "Д", "tok_out"),
    ("Цена входа Groq", 0.15, "$/млн", "", "console.groq.com, проверено 29.11.2026", "И", "p_in"),
    ("Цена выхода Groq", 0.60, "$/млн", "", "console.groq.com, проверено 29.11.2026", "И", "p_out"),
    ("Курс", 95, "₽/$", "", "условный", "Д", "usd"),
    ("— B2B: заказчик —", None, "", "", "", "", None),
    ("Подходящая аудитория в тесте (получили приглашение)", 0, "чел.", "период", "запрос партнёру", "П", "aud"),
    ("Базовая конверсия в первое прослушивание (контроль)", 0, "доля", "", "запрос партнёру", "П", "conv_base"),
    ("Конверсия в тесте", 0, "доля", "", "результат пилота", "П", "conv_test"),
    ("Доля охвата при масштабировании", 1, "доля", "", "", "Д", "reach"),
    ("Маржинальный вклад одной доп. активации", 0, "₽", "", "согласовать с партнёром", "П", "margin_act"),
    ("Горизонт оценки", 12, "мес", "", "", "Д", "horizon"),
    ("Интеграция (разово, платёж Unison)", 0, "₽", "", "сценарий цены", "Д", "b2b_integration"),
    ("Пилот (платёж Unison)", 0, "₽", "", "бесплатно / себестоимость / фикс", "Д", "b2b_pilot"),
    ("Ежемесячный платёж Unison", 0, "₽", "мес", "", "Д", "b2b_monthly"),
    ("Собственная разработка партнёра (разово)", 0, "₽", "", "оценка команды партнёра", "П", "p_dev"),
    ("Эксплуатация и поддержка у партнёра", 0, "₽", "мес", "", "П", "p_ops"),
    ("Дополнительные права", 0, "₽", "мес", "", "П", "p_rights"),
    ("Издержки Unison на пилот", 0, "₽", "", "команда, сервер, аналитика", "Д", "u_pilot_cost"),
    ("Издержки Unison на сопровождение", 0, "₽", "мес", "", "Д", "u_monthly_cost"),
]
r = 4
for label, val, unit, per, src, st, nm in inputs:
    ws.cell(row=r, column=1, value=label)
    if nm is None:
        ws.cell(row=r, column=1).font = BOLD
    else:
        c = ws.cell(row=r, column=2, value=val)
        c.fill = INPUT
        ws.cell(row=r, column=3, value=unit)
        ws.cell(row=r, column=4, value=per)
        ws.cell(row=r, column=5, value=src)
        ws.cell(row=r, column=6, value=st)
        ws.cell(row=r, column=7, value=nm)
        name(ws, f"$B${r}", nm)
    r += 1

# ---------------------------------------------------------------- Сценарии
sc = wb.create_sheet("Сценарии")
sc["A1"] = "Сценарии. Активное значение берётся по номеру сценария из листа «Исходные»."
sc["A1"].font = BOLD
header(sc, 3, ["Драйвер", "Пессимистичный", "Базовый", "Оптимистичный", "Активный", "Ед.", "Имя"],
       [44, 15, 12, 15, 12, 10, 14])
drivers = [
    ("Новых ведущих в месяц", 20, 50, 120, "чел.", "s_hosts"),
    ("Доля дошедших до первого совместного сеанса", 0.4, 0.6, 0.8, "доля", "s_first"),
    ("Доля с самостоятельным повтором", 0.15, 0.3, 0.5, "доля", "s_repeat"),
    ("Доля оплативших среди повторивших", 0.05, 0.1, 0.2, "доля", "s_pay"),
    ("Отток платящих в месяц", 0.25, 0.15, 0.08, "доля", "s_churn"),
    ("Цена подписки", 149, 199, 299, "₽/мес", "s_price"),
    ("Права на музыку на платящего", 30, 10, 0, "₽/мес", "s_rights"),
    ("Множитель нагрузки на комнату", 1.5, 1, 0.8, "×", "s_load"),
    ("Месяц подключения B2B-партнёра (0 — нет)", 0, 9, 6, "мес", "s_b2b_month"),
]
for i, (lbl, a, b, c3, unit, nm) in enumerate(drivers, start=4):
    sc.cell(row=i, column=1, value=lbl)
    for j, v in enumerate((a, b, c3), start=2):
        sc.cell(row=i, column=j, value=v).fill = INPUT
    sc.cell(row=i, column=5, value=f"=INDEX(B{i}:D{i},scenario)").font = BOLD
    sc.cell(row=i, column=6, value=unit)
    sc.cell(row=i, column=7, value=nm)
    name(sc, f"$E${i}", nm)
sc.cell(row=15, column=1, value="Все значения сценариев — допущения команды. Заменять по мере появления данных пилота.")

# ---------------------------------------------------------------- Себестоимость
cs = wb.create_sheet("Себестоимость комнаты")
header(cs, 1, ["Составляющая", "Формула (словами)", "Значение", "Ед."], [30, 70, 14, 10])
rows = [
    ("Объём одного трека", "битрейт × длительность / 8 / 1000", "=kbps*track_sec/8/1000", "МБ"),
    ("Трафик на комнату", "слушатели × прослушивания × МБ трека / 1000 × множитель нагрузки", "=listeners*plays*C2/1000*s_load", "ГБ"),
    ("Стоимость трафика", "ГБ × доля сверх пакета × цена ГБ", "=C3*billable*gb_price", "₽"),
    ("Хранение", "загрузки × МБ / 1000 × цена ГБ·мес × дни / 30", "=uploads*upload_mb/1000*store_price*store_days/30", "₽"),
    ("ИИ-диджей", "запросы × (вход × цена + выход × цена) / 1e6 × курс", "=dj_req*(tok_in*p_in+tok_out*p_out)/1000000*usd", "₽"),
    ("Итого на комнату", "трафик + хранение + ИИ", "=C4+C5+C6", "₽"),
    ("Итого на слушателя", "итого / слушатели", "=C7/listeners", "₽"),
]
for i, (a, b, f, u) in enumerate(rows, start=2):
    cs.cell(row=i, column=1, value=a)
    cs.cell(row=i, column=2, value=b)
    cs.cell(row=i, column=3, value=f)
    cs.cell(row=i, column=4, value=u)
name(cs, "$C$7", "room_cost")
cs.cell(row=10, column=1, value="Проверка: при исходных ECONOMICS.md (множитель 1) итог ≈ 0,52 ₽ на комнату и ≈ 0,13 ₽ на слушателя.")
cs.cell(row=11, column=1, value="Не включено: доля VPS, CPU на транскодирование, поддержка. Транскодирование считать отдельно после замера.")

# ---------------------------------------------------------------- Безубыточность
be = wb.create_sheet("Безубыточность B2C")
header(be, 1, ["Показатель", "Формула (словами)", "Значение", "Ед."], [44, 70, 14, 10])
rows = [
    ("Постоянные расходы", "VPS + домен + бэкапы + прочее", "=vps+domain+backup+other_fixed", "₽/мес"),
    ("Переменные на платящего, включая комнаты и права", "25 ₽ + комнаты × себестоимость + права", "=var_payer+rooms_payer*room_cost+s_rights", "₽/мес"),
    ("Вклад платящего", "цена − комиссия − переменные", "=s_price*(1-fee)-C3", "₽/мес"),
    ("Точка безубыточности (без бесплатных комнат)", "ОКРВВЕРХ(постоянные / вклад)", "=IF(C4>0,ROUNDUP(C2/C4,0),\"вклад ≤ 0\")", "платящих"),
    ("То же по ранним 6 000 ₽", "ОКРВВЕРХ(6000 / вклад) — при 199 ₽ и вкладе 168,03 давало 36", "=IF(C4>0,ROUNDUP(fixed_legacy/C4,0),\"вклад ≤ 0\")", "платящих"),
]
for i, (a, b, f, u) in enumerate(rows, start=2):
    be.cell(row=i, column=1, value=a)
    be.cell(row=i, column=2, value=b)
    be.cell(row=i, column=3, value=f)
    be.cell(row=i, column=4, value=u)
be.cell(row=8, column=1, value="С бесплатными комнатами точку ищем в помесячной модели — первый месяц с результатом ≥ 0.")
be.cell(row=10, column=1, value="Чувствительность: точка безубыточности при разной цене").font = BOLD
header(be, 11, ["Цена, ₽/мес", "Вклад", "Платящих"], None)
for i, p in enumerate([99, 149, 199, 249, 299, 399], start=12):
    be.cell(row=i, column=1, value=p).fill = INPUT
    be.cell(row=i, column=2, value=f"=A{i}*(1-fee)-$C$3")
    be.cell(row=i, column=3, value=f"=IF(B{i}>0,ROUNDUP($C$2/B{i},0),\"—\")")

# ---------------------------------------------------------------- Помесячно
pm = wb.create_sheet("Помесячно 12 мес")
labels = [
    "Месяц",
    "Новые ведущие",
    "Дошли до первого сеанса",
    "Повторили",
    "Новые платящие",
    "Активные платящие (конец месяца)",
    "Выручка B2C",
    "Комиссия",
    "Переменные платящих",
    "Бесплатные комнаты, ₽",
    "Привлечение (CAC)",
    "Постоянные",
    "Выручка B2B (ежемесячный платёж)",
    "Издержки B2B",
    "Результат месяца",
    "Деньги на конец месяца",
]
pm.column_dimensions["A"].width = 36
for i, lb in enumerate(labels, start=1):
    pm.cell(row=i, column=1, value=lb).font = BOLD if i == 1 else Font()
for m in range(1, 13):
    col = get_column_letter(m + 1)
    prev = get_column_letter(m)
    pm.column_dimensions[col].width = 11
    pm[f"{col}1"] = m
    pm[f"{col}2"] = "=s_hosts"
    pm[f"{col}3"] = f"={col}2*s_first"
    pm[f"{col}4"] = f"={col}3*s_repeat"
    pm[f"{col}5"] = f"={col}4*s_pay"
    pm[f"{col}6"] = f"={col}5" if m == 1 else f"={prev}6*(1-s_churn)+{col}5"
    pm[f"{col}7"] = f"={col}6*s_price"
    pm[f"{col}8"] = f"={col}7*fee"
    pm[f"{col}9"] = f"={col}6*(var_payer+rooms_payer*room_cost+s_rights)"
    pm[f"{col}10"] = f"={col}3*rooms_free*room_cost"
    pm[f"{col}11"] = f"={col}2*cac"
    pm[f"{col}12"] = "=vps+domain+backup+other_fixed"
    pm[f"{col}13"] = f"=IF(AND(s_b2b_month>0,{col}1>=s_b2b_month),b2b_monthly,0)"
    pm[f"{col}14"] = f"=IF(AND(s_b2b_month>0,{col}1>=s_b2b_month),u_monthly_cost,0)"
    pm[f"{col}15"] = f"={col}7-{col}8-{col}9-{col}10-{col}11-{col}12+{col}13-{col}14"
    pm[f"{col}16"] = f"=cash0+{col}15" if m == 1 else f"={prev}16+{col}15"
pm["A18"] = "Первый месяц с результатом ≥ 0"
pm["B18"] = '=IFERROR(INDEX(B1:M1,MATCH(TRUE,INDEX(B15:M15>=0,0),0)),"не в горизонте")'
pm["A19"] = "Минимум денег за год (потребность в финансировании, если < 0)"
pm["B19"] = "=MIN(B16:M16)"

# ---------------------------------------------------------------- B2B
bb = wb.create_sheet("B2B эффект и окупаемость")
header(bb, 1, ["Показатель", "Формула (словами)", "Значение", "Ед."], [44, 74, 16, 10])
rows = [
    ("Разница конверсий", "тест − контроль, одинаковый период", "=conv_test-conv_base", "доля"),
    ("Дополнительные активации", "аудитория × разница × охват", "=aud*C2*reach", "чел."),
    ("Денежная выгода за горизонт", "активации × маржинальный вклад (если аудитория указана за месяц — × горизонт)", "=C3*margin_act", "₽"),
    ("Общая стоимость владения", "интеграция + пилот + платёж × горизонт + разработка + (эксплуатация + права) × горизонт", "=b2b_integration+b2b_pilot+b2b_monthly*horizon+p_dev+(p_ops+p_rights)*horizon", "₽"),
    ("Чистый эффект", "выгода − TCO", "=C4-C5", "₽"),
    ("ROI", "чистый эффект / TCO", "=IF(C5>0,C6/C5,\"TCO = 0\")", "доля"),
    ("Минимальный прирост конверсии для окупаемости", "TCO / (аудитория × охват × вклад)", "=IF(aud*reach*margin_act>0,C5/(aud*reach*margin_act),\"нет данных\")", "доля"),
    ("Маржа Unison на пилоте", "цена пилота − издержки", "=b2b_pilot-u_pilot_cost", "₽"),
    ("Маржа Unison в месяц сопровождения", "платёж − издержки", "=b2b_monthly-u_monthly_cost", "₽/мес"),
]
for i, (a, b, f, u) in enumerate(rows, start=2):
    bb.cell(row=i, column=1, value=a)
    bb.cell(row=i, column=2, value=b)
    bb.cell(row=i, column=3, value=f)
    bb.cell(row=i, column=4, value=u)
bb.cell(row=12, column=1, value="Срок окупаемости — первый месяц с неотрицательным накопленным результатом. Помесячно:").font = BOLD
for i, lb in enumerate(["Месяц", "Выгода", "Затраты", "Накопленный результат"], start=13):
    bb.cell(row=i, column=1, value=lb)
for m in range(1, 13):
    col = get_column_letter(m + 1)
    prev = get_column_letter(m)
    bb[f"{col}13"] = m
    bb[f"{col}14"] = "=$C$4/horizon"
    first = "+b2b_integration+b2b_pilot+p_dev" if m == 1 else ""
    bb[f"{col}15"] = f"=b2b_monthly+p_ops+p_rights{first}"
    bb[f"{col}16"] = f"={col}14-{col}15" if m == 1 else f"={prev}16+{col}14-{col}15"
bb["A18"] = "Срок окупаемости, мес"
bb["B18"] = '=IF(C5=0,"нет данных",IFERROR(INDEX(B13:M13,MATCH(TRUE,INDEX(B16:M16>=0,0),0)),"не в горизонте"))'
bb["A20"] = "Пересекающиеся группы: каждый гость учитывается в одной группе по первому приглашению; описать способ в паспорте пилота."

# ---------------------------------------------------------------- Бюджет
bu = wb.create_sheet("Бюджет до вехи")
header(bu, 1, ["Этап", "Статья", "Результат, к которому привязана", "Мес 1", "Мес 2", "Мес 3", "Итого", "Источник / статус"],
       [26, 30, 40, 10, 10, 10, 12, 30])
stages = [
    ("Подготовка пилота", "Аналитика событий (разработка)", "события пишутся, воронка считается"),
    ("Подготовка пилота", "Проверка мобильных и акустики", "device-matrix и протокол синхронизации"),
    ("Подготовка пилота", "Каталог и права", "реестр каталога, ответ юриста"),
    ("B2C-пилот", "Набор участников", "__ пар"),
    ("B2C-пилот", "Инфраструктура", "стенд на время пилота"),
    ("B2C-пилот", "Поддержка участников", ""),
    ("B2B-подготовка", "Интеграционный прототип", "демо на тестовом плеере партнёра"),
    ("Резерв", "10–15 % от суммы", ""),
]
for i, (a, b, c3) in enumerate(stages, start=2):
    bu.cell(row=i, column=1, value=a)
    bu.cell(row=i, column=2, value=b)
    bu.cell(row=i, column=3, value=c3)
    for j in (4, 5, 6):
        bu.cell(row=i, column=j, value=0).fill = INPUT
    bu.cell(row=i, column=7, value=f"=SUM(D{i}:F{i})")
last = 1 + len(stages)
bu.cell(row=last + 1, column=1, value="Итого запрос").font = BOLD
for j in (4, 5, 6, 7):
    L = get_column_letter(j)
    bu.cell(row=last + 1, column=j, value=f"=SUM({L}2:{L}{last})").font = BOLD
bu.cell(row=last + 3, column=1, value="Формула запроса: нужно X ₽ на Y месяцев, чтобы провести пилот на Z парах, измерить [показатели] и получить [результат]. X берётся из ячейки G «Итого», сверить с дорожной картой.")

wb.save(out)
print("saved", out)
