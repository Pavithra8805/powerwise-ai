import csv
import io
from datetime import datetime, timezone
from typing import TypedDict

from pydantic import ValidationError

from app.schemas import CsvIssue, ReadingCreate

REQUIRED_COLUMNS = {"timestamp", "consumption_kwh"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 10_000


class ParsedCsv(TypedDict):
    valid_rows: list[ReadingCreate]
    invalid_rows: list[CsvIssue]
    duplicate_rows: list[CsvIssue]
    row_numbers: dict[tuple[int, datetime], int]


def parse_csv(content: bytes, *, default_household_id: int | None = None) -> ParsedCsv:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("CSV file exceeds the 5 MB upload limit.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("CSV must use UTF-8 encoding.") from error

    reader = csv.DictReader(io.StringIO(text))
    columns = set(reader.fieldnames or [])
    missing_columns = REQUIRED_COLUMNS - columns
    if "household_id" not in columns and default_household_id is None:
        missing_columns.add("household_id")
    if missing_columns:
        raise ValueError(
            "CSV is missing required columns: " + ", ".join(sorted(missing_columns))
        )

    valid_rows: list[ReadingCreate] = []
    invalid_rows: list[CsvIssue] = []
    duplicate_rows: list[CsvIssue] = []
    seen: set[tuple[int, datetime]] = set()
    row_numbers: dict[tuple[int, datetime], int] = {}

    for row_number, row in enumerate(reader, start=2):
        if row_number > MAX_IMPORT_ROWS + 1:
            invalid_rows.append(CsvIssue(row=row_number, reason=f"Import is limited to {MAX_IMPORT_ROWS} data rows."))
            break
        try:
            household_text = (row.get("household_id") or "").strip()
            household_id = (
                int(household_text)
                if household_text
                else default_household_id
            )
            if household_id is None:
                raise ValueError("A household ID is required.")
            timestamp_text = row["timestamp"].strip()
            timestamp = datetime.fromisoformat(timestamp_text.replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            else:
                timestamp = timestamp.astimezone(timezone.utc)
            reading = ReadingCreate(
                household_id=household_id,
                timestamp=timestamp,
                consumption_kwh=float(row["consumption_kwh"]),
            )
        except (AttributeError, TypeError, ValueError, ValidationError) as error:
            invalid_rows.append(
                CsvIssue(
                    row=row_number,
                    reason=f"Invalid timestamp, household ID, or consumption value: {error}",
                )
            )
            continue

        key = (reading.household_id, reading.timestamp)
        if key in seen:
            duplicate_rows.append(
                CsvIssue(row=row_number, reason="Duplicate reading in this CSV file.")
            )
            continue
        seen.add(key)
        row_numbers[key] = row_number
        valid_rows.append(reading)

    return {
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "duplicate_rows": duplicate_rows,
        "row_numbers": row_numbers,
    }
