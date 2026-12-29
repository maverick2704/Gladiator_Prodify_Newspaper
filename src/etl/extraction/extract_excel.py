"""Read the twenty worksheets without altering literals or loading cached formulas."""

from contextlib import closing
from io import BytesIO

from openpyxl import load_workbook

from ..processing.clean import text
from ..config import EXCEL, SHEET_ROWS
from ..logging_utils import Record, Source, at, check
from ..processing.profile import check_header, check_sheets


def extract_excel(raw):
    sheets = {}
    with at(Source(EXCEL)), closing(load_workbook(BytesIO(raw), read_only=True)) as book:
        check_sheets(book.sheetnames)
        for sheet in book:
            name = sheet.title
            with at(Source(EXCEL, name)):
                rows = sheet.iter_rows()
                header = tuple(cell.value for cell in next(rows))
                with at(Source(EXCEL, name, 1, header)):
                    check_header(name, header)
                records = sheets[name] = []
                for number, cells in enumerate(rows, 2):
                    values = dict(zip(header, (c.value for c in cells), strict=True))
                    source = Source(EXCEL, name, number, values)
                    with at(source):
                        check(all(c.data_type != "f" for c in cells), "Unexpected formula")
                        clean = {key: text(v) for key, v in values.items()}
                        check(any(v is not None for v in clean.values()), "Empty record")
                        records.append(Record(source, clean))
                check(len(records) == SHEET_ROWS[name],
                      f"Expected {SHEET_ROWS[name]} rows, got {len(records)}")
    return sheets
