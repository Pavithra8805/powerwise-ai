from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class ReadingCreate(BaseModel):
    household_id: int = Field(default=1, ge=1)
    timestamp: datetime
    consumption_kwh: float = Field(ge=0, le=100_000)

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class ReadingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    household_id: int
    timestamp: datetime
    consumption_kwh: float
    source: str

    @field_serializer("timestamp")
    def serialize_timestamp(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class DailyConsumption(BaseModel):
    date: str
    consumption_kwh: float


class ConsumptionResponse(BaseModel):
    household_id: int
    days: int
    readings_count: int
    daily: list[DailyConsumption]


class OverviewResponse(BaseModel):
    household_id: int
    household_name: str
    days: int
    total_consumption_kwh: float
    average_daily_kwh: float
    previous_period_kwh: float
    change_percent: float | None
    reading_count: int
    previous_reading_count: int
    demo_data: bool
    daily: list[DailyConsumption]


class CsvIssue(BaseModel):
    row: int
    reason: str


class CsvPreviewResponse(BaseModel):
    valid_count: int
    invalid_rows: list[CsvIssue]
    duplicate_rows: list[CsvIssue]
    preview: list[ReadingCreate]


class CsvImportResponse(BaseModel):
    imported_count: int
    invalid_rows: list[CsvIssue]
    duplicate_rows: list[CsvIssue]
