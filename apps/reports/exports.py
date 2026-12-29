"""Turns a report into a CSV or Excel file."""
import csv
import io

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

# Spreadsheet programs run text that starts with these characters as a formula.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")

EXCEL_FORMATS = {
    "date": "dd mmm yyyy",
    "month": "mmm yyyy",
    "year": "yyyy",
    "number": "0",
    "percent": "0.0",
}


def excel_format(value, kind):
    """Return the Excel number format for one value."""
    if kind != "money":
        return EXCEL_FORMATS.get(kind, "General")
    # Indian digit groups. Excel can also choose between these itself, with
    # conditions inside one format, but then negative amounts lose their minus.
    if abs(value or 0) >= 10_000_000:
        return r"##\,##\,##\,##0.00"
    if abs(value or 0) >= 100_000:
        return r"##\,##\,##0.00"
    return "#,##0.00"


def csv_value(value, kind):
    """Write one value as plain text."""
    if value is None:
        return ""
    if isinstance(value, str):
        # A leading ' makes the spreadsheet treat it as text, never as a formula.
        return f"'{value}" if value.startswith(FORMULA_STARTS) else value
    if kind == "month":
        return f"{value:%Y-%m}"
    if kind == "year":
        return f"{value:%Y}"
    if kind == "percent":
        return f"{value:.1f}"
    if kind == "money":
        return f"{value:.2f}"
    return str(value)  # Dates become 2026-12-31


def to_csv(report):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(column.label for column in report.columns)
    for row in [*report.rows, report.totals]:
        writer.writerow(
            csv_value(value, column.kind) for column, value in zip(report.columns, row)
        )
    # "utf-8-sig" adds a marker that lets Excel read ₹ and Indian scripts.
    return output.getvalue().encode("utf-8-sig")


def to_excel(report):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Report"
    bold = Font(bold=True)

    sheet.append([column.label for column in report.columns])
    for row_number, row in enumerate([*report.rows, report.totals], start=2):
        for column_number, (column, value) in enumerate(report.with_columns(row), start=1):
            cell = sheet.cell(row_number, column_number)
            if isinstance(value, str):
                cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
                cell.data_type = "s"  # Text, even if it looks like a formula
            else:
                cell.value = value
                cell.number_format = excel_format(value, column.kind)

    for row in (sheet[1], sheet[sheet.max_row]):  # Headings and totals
        for cell in row:
            cell.font = bold
    for column, cell in zip(report.columns, sheet[1]):
        if column.is_numeric:
            cell.alignment = Alignment(horizontal="right")  # Above their numbers
    for number, column in enumerate(report.columns, start=1):
        sheet.column_dimensions[get_column_letter(number)].width = (
            30 if column.kind == "text" else 16
        )
    sheet.freeze_panes = "A2"  # Headings stay visible while scrolling

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


# format name: (function, file extension, content type)
EXPORT_FORMATS = {
    "csv": (to_csv, "csv", "text/csv; charset=utf-8"),
    "excel": (
        to_excel,
        "xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
}
