from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_serializer, field_validator


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=12, max_length=128)
    household_name: str = Field(min_length=1, max_length=120)

    @field_validator("name", "household_name")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must not be blank.")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class EmailRequest(BaseModel):
    email: EmailStr = Field(max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class TokenRequest(BaseModel):
    token: str = Field(min_length=32, max_length=128)


class PasswordResetConfirmRequest(TokenRequest):
    password: str = Field(min_length=12, max_length=128)


class AuthMessageResponse(BaseModel):
    status: str


class AuthenticatedUserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    household_id: int
    household_name: str


class ReadingCreate(BaseModel):
    household_id: int | None = Field(default=None, ge=1)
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


class TariffUpdate(BaseModel):
    rate_per_kwh: float = Field(gt=0, le=100_000)
    fixed_charge: float = Field(default=0, ge=0, le=1_000_000)
    additional_charges: float = Field(default=0, ge=0, le=1_000_000)


class TariffResponse(BaseModel):
    household_id: int
    configured: bool
    rate_per_kwh: float | None
    fixed_charge: float | None
    additional_charges: float | None


class AnomalyItem(BaseModel):
    date: str
    actual_consumption_kwh: float
    expected_consumption_kwh: float
    difference_kwh: float
    deviation_percent: float
    severity: Literal["low", "medium", "high"]
    explanation: str
    suggested_action: str
    detection_method: Literal["isolation_forest", "statistical"]


class AnomalyReport(BaseModel):
    household_id: int
    lookback_days: int
    readings_analyzed: int
    model_used: Literal["isolation_forest", "statistical"]
    anomalies: list[AnomalyItem]


class RecommendationItem(BaseModel):
    id: str
    title: str
    description: str
    action: str
    evidence: str
    priority: Literal["low", "medium", "high"]
    category: Literal["usage", "anomaly", "data_quality"]


class RecommendationsResponse(BaseModel):
    household_id: int
    lookback_days: int
    method: Literal["local_rules"]
    recommendations: list[RecommendationItem]
    disclaimer: str


class ForecastRequest(BaseModel):
    household_id: int | None = Field(default=None, ge=1)


class ForecastDay(BaseModel):
    date: str
    actual_consumption_kwh: float | None
    forecast_consumption_kwh: float | None


class ForecastResponse(BaseModel):
    household_id: int
    forecast_method: Literal["linear_regression", "historical_average"]
    training_days: int
    elapsed_days: int
    remaining_days: int
    current_period_consumption_kwh: float
    forecast_additional_consumption_kwh: float
    predicted_monthly_consumption_kwh: float
    previous_month_consumption_kwh: float
    change_percent: float | None
    estimated_monthly_bill: float
    rate_per_kwh: float
    fixed_charge: float
    additional_charges: float
    disclaimer: str
    daily: list[ForecastDay]


class ApplianceInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    power_rating_watts: float = Field(gt=0, le=100_000)
    quantity: int = Field(ge=1, le=100)
    current_hours_per_day: float = Field(ge=0, le=24)
    simulated_hours_per_day: float = Field(ge=0, le=24)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Appliance name must not be blank.")
        return normalized


class SimulatorRequest(BaseModel):
    household_id: int | None = Field(default=None, ge=1)
    days_per_month: int = Field(default=30, ge=1, le=31)
    appliances: list[ApplianceInput] = Field(min_length=1, max_length=30)


class ApplianceResult(BaseModel):
    name: str
    current_consumption_kwh: float
    simulated_consumption_kwh: float
    consumption_difference_kwh: float


class SimulatorResponse(BaseModel):
    household_id: int
    days_per_month: int
    rate_per_kwh: float
    current_consumption_kwh: float
    simulated_consumption_kwh: float
    consumption_savings_kwh: float
    current_estimated_cost: float
    simulated_estimated_cost: float
    estimated_cost_savings: float
    appliances: list[ApplianceResult]
    disclaimer: str
