from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Household, MeterReading
from app.schemas import (
    ConsumptionResponse,
    CsvIssue,
    CsvImportResponse,
    CsvPreviewResponse,
    OverviewResponse,
    ReadingCreate,
    ReadingResponse,
)
from app.services.analytics import build_overview, get_daily_consumption, get_household
from app.services.csv_import import MAX_UPLOAD_BYTES, ParsedCsv, parse_csv

router = APIRouter(prefix="/api")


def _validate_household(db: Session, household_id: int) -> None:
    if get_household(db, household_id) is None:
        raise HTTPException(status_code=404, detail="Household not found.")


async def _read_csv(file: UploadFile) -> bytes:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Upload a file with the .csv extension.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="CSV file exceeds the 5 MB upload limit.")
    return content


def _existing_reading_keys(db: Session, rows: list[ReadingCreate]) -> set[tuple[int, datetime]]:
    if not rows:
        return set()
    household_ids = {row.household_id for row in rows}
    start = min(row.timestamp for row in rows)
    end = max(row.timestamp for row in rows)
    existing = db.scalars(
        select(MeterReading).where(
            MeterReading.household_id.in_(household_ids),
            MeterReading.timestamp >= start,
            MeterReading.timestamp <= end,
        )
    ).all()
    return {(reading.household_id, _as_utc(reading.timestamp)) for reading in existing}


def _classify_csv_rows(db: Session, parsed: ParsedCsv) -> list[ReadingCreate]:
    rows = parsed["valid_rows"]
    household_ids = {row.household_id for row in rows}
    existing_households = set(
        db.scalars(select(Household.id).where(Household.id.in_(household_ids))).all()
    ) if household_ids else set()
    existing_keys = _existing_reading_keys(
        db, [row for row in rows if row.household_id in existing_households]
    )
    accepted = []

    for row in rows:
        key = (row.household_id, row.timestamp)
        row_number = parsed["row_numbers"][key]
        if row.household_id not in existing_households:
            parsed["invalid_rows"].append(
                CsvIssue(
                    row=row_number,
                    reason=f"Household {row.household_id} does not exist.",
                )
            )
        elif key in existing_keys:
            parsed["duplicate_rows"].append(
                CsvIssue(
                    row=row_number,
                    reason="Reading already exists for this household and timestamp.",
                )
            )
        else:
            accepted.append(row)
    return accepted


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/analytics/overview", response_model=OverviewResponse)
def overview(
    days: int = Query(default=30, ge=7, le=90),
    household_id: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    result = build_overview(db, household_id, days)
    if result is None:
        raise HTTPException(status_code=404, detail="Household not found.")
    return result


@router.get("/analytics/consumption", response_model=ConsumptionResponse)
def consumption(
    days: int = Query(default=30, ge=7, le=90),
    household_id: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    _validate_household(db, household_id)
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days - 1)
    daily, count = get_daily_consumption(db, household_id, start_date, end_date)
    return {"household_id": household_id, "days": days, "readings_count": count, "daily": daily}


@router.get("/readings", response_model=list[ReadingResponse])
def readings(
    household_id: int = Query(default=1, ge=1),
    limit: int = Query(default=30, ge=1, le=500),
    db: Session = Depends(get_db),
):
    _validate_household(db, household_id)
    return db.scalars(
        select(MeterReading)
        .where(MeterReading.household_id == household_id)
        .order_by(MeterReading.timestamp.desc())
        .limit(limit)
    ).all()


@router.post("/readings", response_model=ReadingResponse, status_code=201)
def create_reading(payload: ReadingCreate, db: Session = Depends(get_db)):
    _validate_household(db, payload.household_id)
    reading = MeterReading(**payload.model_dump(), source="manual")
    db.add(reading)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="A reading already exists for this household and timestamp.") from error
    db.refresh(reading)
    return reading


@router.post("/readings/upload/preview", response_model=CsvPreviewResponse)
async def preview_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await _read_csv(file)
    try:
        result = parse_csv(content)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    accepted = _classify_csv_rows(db, result)
    return {
        "valid_count": len(accepted),
        "invalid_rows": result["invalid_rows"],
        "duplicate_rows": result["duplicate_rows"],
        "preview": accepted[:10],
    }


@router.post("/readings/upload", response_model=CsvImportResponse)
async def upload_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await _read_csv(file)
    try:
        result = parse_csv(content)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    accepted = _classify_csv_rows(db, result)
    to_import = [MeterReading(**row.model_dump(), source="csv") for row in accepted]
    db.add_all(to_import)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="A reading was added concurrently; retry the CSV import.") from error
    return {
        "imported_count": len(to_import),
        "invalid_rows": result["invalid_rows"],
        "duplicate_rows": result["duplicate_rows"],
    }
