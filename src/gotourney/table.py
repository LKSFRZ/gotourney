"""Reading and writing simple tables as CSV files.

A table is a header row followed by one record per non-empty row.

Written so that a double-click opens it correctly in German Excel and in LibreOffice:
``;`` as separator, UTF-8 with a byte order mark (otherwise Excel garbles umlauts) and a
decimal comma (``6,5``; Excel in German turns ``6.5`` into a date).

Reading is tolerant of hand edits in either program: the separator (``;``, ``,`` or tab) is taken
from the header row, files saved by Excel without UTF-8 are read as Windows-1252, extra columns
are ignored, header names are matched case-insensitively and empty rows are skipped. Numbers are
accepted with a decimal comma or point (see ``number``).
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

SEPARATOR = ";"
_SEPARATORS = (";", ",", "\t")


class TableError(Exception):
    pass


@dataclass
class Row:
    """One record of a table. ``line`` is the 1-based row number in the file (header = 1)."""

    line: int
    values: dict[str, str]

    def get(self, column: str, default: str | None = None) -> str | None:
        v = self.values.get(column.lower())
        return default if v is None or v == "" else v

    def text(self, column: str) -> str:
        return (self.values.get(column.lower()) or "").strip()


@dataclass
class Sheet:
    header: list[str]
    rows: list[Row]


def number(text: str) -> float:
    """A number typed by hand: '6,5' or '6.5'. Raises ValueError."""
    return float(text.strip().replace(",", "."))


# ---------------------------------------------------------------- reading

def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")      # e.g. "CSV" saved by Excel on Windows


def _separator(first_line: str) -> str:
    return max(_SEPARATORS, key=first_line.count) if any(s in first_line for s in _SEPARATORS) else SEPARATOR


def read_table(path: Path) -> Sheet:
    path = Path(path)
    if not path.exists():
        raise TableError(f"{path} not found")
    try:
        text = _decode(path.read_bytes())
    except OSError as e:
        raise TableError(f"{path}: cannot read file ({e})") from e
    lines = text.splitlines()
    if not lines:
        return Sheet([], [])
    try:
        raw = list(csv.reader(io.StringIO(text, newline=""), delimiter=_separator(lines[0])))
    except csv.Error as e:
        raise TableError(f"{path}: cannot read file ({e})") from e
    while raw and not any(c.strip() for c in raw[-1]):
        raw.pop()
    if not raw:
        return Sheet([], [])
    header = [h.strip() for h in raw[0]]
    keys = [h.lower() for h in header]
    rows: list[Row] = []
    for i, values in enumerate(raw[1:], start=2):
        if not any(v.strip() for v in values):
            continue
        rows.append(Row(i, {k: v.strip() for k, v in zip(keys, values) if k}))
    return Sheet(header, rows)


def require_columns(sheet: Sheet, path: Path, columns: Sequence[str]) -> None:
    have = {h.lower() for h in sheet.header}
    missing = [c for c in columns if c.lower() not in have]
    if missing:
        raise TableError(f"{Path(path).name}: missing column(s): {', '.join(missing)}")


# ---------------------------------------------------------------- writing

def _cell(value: Any) -> str:
    if value is None or value is False:
        return ""
    if value is True:
        return "x"
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value).replace(".", ",")
    return str(value)


def write_table(path: Path, header: Sequence[str], rows: Sequence[Sequence[Any]]) -> None:
    """Write a table atomically (temporary file + rename)."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=SEPARATOR, lineterminator="\r\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([_cell(v) for v in row])
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(buf.getvalue().encode("utf-8-sig"))
    try:
        tmp.replace(path)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        raise TableError(f"{path.name} is open in another program (e.g. Excel). Close it, then try again.") from None
