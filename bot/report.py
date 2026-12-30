"""Файл «Выгрузить подписки»: прогноз дохода и список подписок. Данные считает backend (/report)."""
import calendar
from datetime import datetime, timedelta, timezone
from io import BytesIO

import xlsxwriter

from bot.utils import plan_label

MSK = timezone(timedelta(hours=3))
MONTHS = ("Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь",
          "Ноябрь", "Декабрь")
KINDS = {
    "paid": "оплачивает", "estimate": "оценка (период неизвестен)", "trial": "пробный период",
    "bonus": "бесплатные дни", "expired": "закончилась", "disabled": "отключена",
}
EXACT, ESTIMATE = "точно", "оценка"


def _local(value: str | None) -> datetime | None:
    # Excel не хранит часовой пояс: пишем московское время
    return datetime.fromisoformat(value).astimezone(MSK).replace(tzinfo=None) if value else None


def _month(day: datetime) -> str:
    return f"{MONTHS[day.month - 1]} {day.year}"


def _months(start: datetime, end: datetime) -> list[tuple[str, str]]:
    """Месяцы прогноза: (название, какие дни в него входят)."""
    result, day = [], start
    while day.date() < end.date():
        last = day.replace(day=calendar.monthrange(day.year, day.month)[1])
        result.append((_month(day), f"{day:%d.%m}–{min(last, end - timedelta(days=1)):%d.%m}"))
        day = last + timedelta(days=1)
    return result


def _money(value: float) -> str:
    return f"{value:,.0f}".replace(",", " ") + " ₽"


def build_report(report: dict) -> tuple[bytes, str]:
    """Возвращает файл и подпись к нему."""
    start, end = _local(report["from"]), _local(report["until"])
    last_day = end - timedelta(days=1)
    renewals = [{**r, "date": _local(r["date"]), "net": round(r["price"] * (1 - r["commission"] / 100), 2),
                 "basis": ESTIMATE if r["estimate"] else EXACT} for r in report["renewals"]]
    subscriptions = report["subscriptions"]

    output = BytesIO()
    # Имена и почты вводят клиенты: строка с «=» не должна стать формулой
    book = xlsxwriter.Workbook(output, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    style = lambda **kw: book.add_format({"font_name": "Arial", "font_size": 10, "valign": "vcenter", **kw})
    title, text = style(bold=True, font_size=14), style()
    number = style(align="left")
    note = style(font_color="#666666", text_wrap=True, valign="top")
    head = style(bold=True, bg_color="#DCEAF7", bottom=1, text_wrap=True, align="center")
    money, count = style(num_format='#,##0 "₽"'), style(num_format="#,##0.#")
    total_text, total_money = style(bold=True, top=1), style(bold=True, top=1, num_format='#,##0 "₽"')
    total_count = style(bold=True, top=1, num_format="#,##0.#")
    editable = style(bold=True, num_format="0%", bg_color="#FFF2CC", border=1, align="center")
    day, moment = (style(num_format=f, align="left") for f in ("dd.mm.yyyy", "dd.mm.yyyy hh:mm"))
    percent = style(num_format='0.##"%"')

    forecast, subs, detail = (book.add_worksheet(name) for name in ("Прогноз", "Подписки", "Продления"))

    for sheet in (forecast, subs, detail):
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)

    # ===== Прогноз =====
    forecast.hide_gridlines(2)
    forecast.set_column("A:A", 24, text)
    forecast.set_column("B:J", 14, text)
    forecast.write("A1", "Прогноз дохода на 6 месяцев", title)
    forecast.write("A2", f"{start:%d.%m.%Y} – {last_day:%d.%m.%Y}, время московское", style(font_color="#666666"))
    forecast.write("A4", "Доля продлений", style(bold=True))
    forecast.write("B4", 1, editable)
    forecast.data_validation("B4", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1,
                                    "error_message": "Введите долю от 0% до 100%"})
    forecast.merge_range("C4:J4", "Измените процент, и таблица пересчитается. Доля применяется к каждому продлению: "
                         "при 70% до второго продления дойдут 49% клиентов.", note)
    forecast.set_row(3, 30)
    forecast.merge_range("A6:B6", "", head)
    for cells, name in (("C6:E6", "Период известен"), ("F6:H6", "Оценка"), ("I6:J6", "Всего")):
        forecast.merge_range(cells, name, head)
    forecast.write_row("A7", ["Месяц", "Дни"] + ["Продлений", "Выручка", "После комиссии"] * 2
                       + ["Выручка", "После комиссии"], head)
    forecast.set_row(6, 28)

    last = max(len(renewals) + 1, 2)
    column = lambda c: f"'Продления'!${c}$2:${c}${last}"
    row = 7
    months = _months(start, end)
    for month, days in months:
        forecast.write_row(row, 0, [month, days], text)
        for col, basis in ((2, EXACT), (5, ESTIMATE)):
            mine = [r for r in renewals if _month(r["date"]) == month and r["basis"] == basis]
            condition = (f'({column("B")}=$A{row + 1})*({column("J")}="{basis}")*($B$4^{column("F")})')
            # Готовые значения рядом с формулами: их видно и в просмотре на телефоне, где формулы не считаются
            for shift, amount, fmt, value in (
                    (0, "", count, len(mine)),
                    (1, f'*{column("G")}', money, sum(r["price"] for r in mine)),
                    (2, f'*{column("I")}', money, sum(r["net"] for r in mine))):
                forecast.write_formula(row, col + shift, f"=SUMPRODUCT({condition}{amount})", fmt, round(value, 2))
        mine = [r for r in renewals if _month(r["date"]) == month]
        forecast.write_formula(row, 8, f"=D{row + 1}+G{row + 1}", money, round(sum(r["price"] for r in mine), 2))
        forecast.write_formula(row, 9, f"=E{row + 1}+H{row + 1}", money, round(sum(r["net"] for r in mine), 2))
        row += 1
    forecast.write_row(row, 0, ["Итого", ""], total_text)
    exact, estimate = ([r for r in renewals if r["basis"] == b] for b in (EXACT, ESTIMATE))
    gross, net = (lambda rows: round(sum(r["price"] for r in rows), 2)), (lambda rows: round(sum(r["net"] for r in rows), 2))
    totals = (len(exact), gross(exact), net(exact), len(estimate), gross(estimate), net(estimate),
              gross(renewals), net(renewals))
    for col, value in enumerate(totals, start=2):
        letter = "ABCDEFGHIJ"[col]
        forecast.write_formula(row, col, f"=SUM({letter}8:{letter}{row})",
                               total_count if col in (2, 5) else total_money, value)
    row += 2
    fallback = plan_label(report["fallback_plan"]) if report["fallback_plan"] else None
    for line in (
        "Как считается: клиент с действующей подпиской продлевает её в день окончания на тот же период, что оплатил "
        "последним, по сегодняшней цене тарифа.",
        f"Оценка: периода последней оплаты нет в базе (или этот тариф удалён), поэтому взят тариф «{fallback}»."
        if fallback else "Тарифов нет, поэтому прогноз пуст.",
        "Не учитываются: пробные и бесплатные дни, закончившиеся и отключённые подписки, скидки, сброс трафика, "
        "новые клиенты.",
        "Комиссия берётся из раздела «Цены подписки» в боте.",
    ):
        forecast.merge_range(row, 0, row, 9, line, note)
        forecast.set_row(row, 28)
        row += 1

    # ===== Подписки =====
    headers = ["Telegram ID", "Клиент №", "Имя в панели", "Email", "Тип", "Последний период", "Последняя оплата",
               "Сумма", "Действует до", "Включена", "Автопродление", "Подписка создана", "Клиент с", "ID подписки"]
    subs.write_row(0, 0, headers, head)
    for i, s in enumerate(subscriptions, start=1):
        values = [
            (s["tg_id"], number), (s["client_id"], number), (s["username"], text), (s["email"], text),
            (KINDS.get(s["kind"], s["kind"]), text), (plan_label(s["plan"]) if s["plan"] else None, text),
            (_local(s["last_paid_at"]), moment), (s["last_paid_price"], money), (_local(s["expires_at"]), moment),
            ("да" if s["is_active"] else "нет", text), ("да" if s["auto_renew"] else "нет", text),
            (_local(s["issued_at"]), moment), (_local(s["created_at"]), moment), (s["uuid"], text),
        ]
        for col, (value, fmt) in enumerate(values):
            subs.write(i, col, value, fmt)
    for col, width in enumerate((14, 10, 16, 24, 27, 14, 17, 10, 17, 10, 14, 17, 17, 20)):
        subs.set_column(col, col, width)
    subs.freeze_panes(1, 0)
    subs.autofilter(0, 0, max(len(subscriptions), 1), len(headers) - 1)

    # ===== Продления =====
    headers = ["Дата", "Месяц", "Telegram ID", "Клиент №", "Период", "Продление №", "Цена", "Комиссия",
               "После комиссии", "Основание"]
    detail.write_row(0, 0, headers, head)
    for i, r in enumerate(renewals, start=1):
        for col, (value, fmt) in enumerate((
                (r["date"], day), (_month(r["date"]), text), (r["tg_id"], number), (r["client_id"], number),
                (plan_label(r["plan"]), text), (r["number"], number), (r["price"], money),
                (r["commission"], percent), (r["net"], money), (r["basis"], text))):
            detail.write(i, col, value, fmt)
    for col, width in enumerate((12, 16, 14, 11, 12, 15, 11, 12, 16, 14)):
        detail.set_column(col, col, width)
    detail.freeze_panes(1, 0)
    detail.autofilter(0, 0, max(len(renewals), 1), len(headers) - 1)
    book.close()

    amount = {kind: sum(s["kind"] == kind for s in subscriptions) for kind in KINDS}
    caption = [
        "📊 Подписки и прогноз дохода", "",
        f"Всего подписок: {len(subscriptions)}",
        f"• платят, период известен: {amount['paid']}",
        f"• платят, период неизвестен: {amount['estimate']}",
        f"• пробный период: {amount['trial']}",
        f"• бесплатные дни: {amount['bonus']}",
        f"• закончились: {amount['expired']}",
        f"• отключены: {amount['disabled']}", "",
        f"Прогноз на 6 месяцев, до {last_day:%d.%m.%Y}: {_money(gross(renewals))}",
        f"После комиссии: {_money(net(renewals))}",
        f"Из них оценка: {_money(net(estimate))}", "",
        "Это максимум: если продлят все. Долю продлений можно изменить в файле.",
    ]
    return output.getvalue(), "\n".join(caption)
