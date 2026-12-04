import csv
import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from io import StringIO

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.auth import (
    SESSION_COOKIE_NAME,
    get_current_user,
    require_trusted_origin,
)
from app.core.config import get_settings
from app.models import (
    AuthActionToken,
    Household,
    MeterReading,
    TariffSettings,
    User,
    UserCredential,
    UserEmailStatus,
    UserSession,
)
from app.schemas import (
    AuthMessageResponse,
    AuthenticatedUserResponse,
    AnomalyReport,
    EmailRequest,
    ForecastRequest,
    ForecastResponse,
    ConsumptionResponse,
    CsvIssue,
    CsvImportResponse,
    CsvPreviewResponse,
    LoginRequest,
    OverviewResponse,
    PasswordResetConfirmRequest,
    ReadingCreate,
    ReadingResponse,
    RegisterRequest,
    RecommendationsResponse,
    SimulatorRequest,
    SimulatorResponse,
    TariffResponse,
    TariffUpdate,
    TokenRequest,
)
from app.services.analytics import build_overview, get_daily_consumption
from app.services.authentication import (
    EMAIL_VERIFICATION_DURATION,
    PASSWORD_RESET_DURATION,
    SESSION_DURATION,
    create_action_token,
    create_session,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.services.auth_email import EmailDeliveryError, email_delivery_configured, send_auth_email
from app.services.auth_rate_limit import enforce_rate_limit
from app.services.anomaly_detection import analyze_household
from app.services.csv_import import MAX_UPLOAD_BYTES, ParsedCsv, parse_csv
from app.services.forecasting import calculate_forecast
from app.services.recommendations import build_recommendations
from app.services.simulator import calculate_simulation
from app.services.tariffs import get_tariff, save_tariff

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)
REGISTER_LIMIT = 5
LOGIN_LIMIT = 10
EMAIL_ACTION_LIMIT = 5
TOKEN_ACTION_LIMIT = 10
LOGIN_WINDOW = timedelta(minutes=15)
EMAIL_ACTION_WINDOW = timedelta(hours=1)


def _client_identity(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _require_email_delivery() -> None:
    if not email_delivery_configured():
        raise HTTPException(
            status_code=503,
            detail="Email delivery is not configured. Configure SMTP and try again.",
        )


def _auth_email_link(path: str, token: str) -> str:
    base_url = get_settings().frontend_base_url.rstrip("/")
    return f"{base_url}/{path}?token={token}"


def _household_for_user(
    db: Session,
    user: User,
    household_id: int | None = None,
) -> Household:
    query = select(Household).where(Household.user_id == user.id)
    if household_id is not None:
        query = query.where(Household.id == household_id)
    household = db.scalar(query.order_by(Household.id).limit(1))
    if household is None:
        raise HTTPException(status_code=404, detail="Household not found.")
    return household


def _set_session_cookie(response: Response, token: str) -> None:
    secure = get_settings().auth_cookie_secure
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=int(SESSION_DURATION.total_seconds()),
        path="/api",
        httponly=True,
        secure=secure,
        # Cross-site deployments (frontend on Netlify, API on Render) require
        # SameSite=None; keep Lax for same-site/local development.
        samesite="none" if secure else "lax",
    )


def _authenticated_user_response(user: User, household: Household) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "household_id": household.id,
        "household_name": household.household_name,
    }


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


def _classify_csv_rows(
    db: Session,
    parsed: ParsedCsv,
    owned_household_id: int,
) -> list[ReadingCreate]:
    rows = parsed["valid_rows"]
    existing_households = {owned_household_id}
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
                    reason=f"Household {row.household_id} is not available.",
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


def _serialize_tariff(household_id: int, tariff: TariffSettings | None) -> dict:
    if tariff is None:
        return {
            "household_id": household_id,
            "configured": False,
            "rate_per_kwh": None,
            "fixed_charge": None,
            "additional_charges": None,
        }
    return {
        "household_id": household_id,
        "configured": True,
        "rate_per_kwh": tariff.rate_per_kwh,
        "fixed_charge": tariff.fixed_charge,
        "additional_charges": tariff.additional_charges,
    }


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post(
    "/auth/register",
    response_model=AuthMessageResponse,
    status_code=202,
    dependencies=[Depends(require_trusted_origin)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    _require_email_delivery()
    enforce_rate_limit(
        db,
        [f"register:ip:{_client_identity(request)}"],
        attempts=REGISTER_LIMIT,
        window=EMAIL_ACTION_WINDOW,
    )
    existing_user = db.scalar(
        select(User).where(func.lower(User.email) == payload.email)
    )
    if existing_user is not None:
        return {"status": "if_account_needs_verification_email_was_sent"}

    user = User(name=payload.name, email=payload.email)
    db.add(user)
    try:
        db.flush()
        household = Household(
            user_id=user.id,
            household_name=payload.household_name,
        )
        db.add(household)
        db.flush()
        db.add(UserCredential(user_id=user.id, password_hash=hash_password(payload.password)))
        db.add(UserEmailStatus(user_id=user.id))
        token = create_action_token(
            db,
            user.id,
            "verify_email",
            EMAIL_VERIFICATION_DURATION,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.info("Registration request matched an existing account.")
        return {"status": "if_account_needs_verification_email_was_sent"}

    link = _auth_email_link("verify-email", token)
    try:
        send_auth_email(
            user.email,
            "Verify your PowerWise AI email",
            f"Verify your email address by opening this link within 24 hours:\n\n{link}\n",
        )
    except EmailDeliveryError as error:
        logger.exception("Could not send account verification email.")
        raise HTTPException(
            status_code=503,
            detail="The account was created, but its verification email could not be sent. Try resending it.",
        ) from error
    return {"status": "if_account_needs_verification_email_was_sent"}


@router.post(
    "/auth/login",
    response_model=AuthenticatedUserResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(
        db,
        [
            f"login:ip:{_client_identity(request)}",
            f"login:email:{payload.email}",
        ],
        attempts=LOGIN_LIMIT,
        window=LOGIN_WINDOW,
    )
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email))
    credential = (
        db.get(UserCredential, user.id)
        if user is not None
        else None
    )
    if credential is None or not verify_password(payload.password, credential.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")

    email_status = db.get(UserEmailStatus, user.id)
    if (
        get_settings().email_verification_required
        and (email_status is None or email_status.verified_at is None)
    ):
        raise HTTPException(
            status_code=403,
            detail="Verify your email address before signing in.",
        )

    household = db.scalar(
        select(Household)
        .where(Household.user_id == user.id)
        .order_by(Household.id)
        .limit(1)
    )
    if household is None:
        raise HTTPException(status_code=403, detail="This account does not have a household.")

    token, _ = create_session(db, user.id)
    db.commit()
    _set_session_cookie(response, token)
    return _authenticated_user_response(user, household)


@router.post(
    "/auth/verify-email",
    response_model=AuthMessageResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def verify_email(
    payload: TokenRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(
        db,
        [f"verify:ip:{_client_identity(request)}"],
        attempts=TOKEN_ACTION_LIMIT,
        window=LOGIN_WINDOW,
    )
    now = datetime.now(timezone.utc)
    user_id = db.scalar(
        delete(AuthActionToken)
        .where(
            AuthActionToken.token_hash == hash_session_token(payload.token),
            AuthActionToken.purpose == "verify_email",
            AuthActionToken.expires_at > now,
        )
        .returning(AuthActionToken.user_id)
    )
    if user_id is None:
        db.rollback()
        raise HTTPException(status_code=400, detail="This verification link is invalid or expired.")

    email_status = db.get(UserEmailStatus, user_id)
    if email_status is None:
        db.rollback()
        raise HTTPException(status_code=400, detail="This verification link is invalid or expired.")
    email_status.verified_at = now
    db.execute(
        delete(AuthActionToken).where(
            AuthActionToken.user_id == user_id,
            AuthActionToken.purpose == "verify_email",
        )
    )
    db.commit()
    return {"status": "email_verified"}


@router.post(
    "/auth/resend-verification",
    response_model=AuthMessageResponse,
    status_code=202,
    dependencies=[Depends(require_trusted_origin)],
)
def resend_verification(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    _require_email_delivery()
    enforce_rate_limit(
        db,
        [
            f"verification-resend:ip:{_client_identity(request)}",
            f"verification-resend:email:{payload.email}",
        ],
        attempts=EMAIL_ACTION_LIMIT,
        window=EMAIL_ACTION_WINDOW,
    )
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email))
    if user is not None:
        email_status = db.get(UserEmailStatus, user.id)
        if email_status is not None and email_status.verified_at is None:
            token = create_action_token(
                db,
                user.id,
                "verify_email",
                EMAIL_VERIFICATION_DURATION,
            )
            db.commit()
            link = _auth_email_link("verify-email", token)
            try:
                send_auth_email(
                    user.email,
                    "Verify your PowerWise AI email",
                    f"Verify your email address by opening this link within 24 hours:\n\n{link}\n",
                )
            except EmailDeliveryError as error:
                logger.exception("Could not resend account verification email.")
                raise HTTPException(
                    status_code=503,
                    detail="The verification email could not be sent. Try again later.",
                ) from error
    return {"status": "if_account_needs_verification_email_was_sent"}


@router.post(
    "/auth/password-reset/request",
    response_model=AuthMessageResponse,
    status_code=202,
    dependencies=[Depends(require_trusted_origin)],
)
def request_password_reset(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    _require_email_delivery()
    enforce_rate_limit(
        db,
        [
            f"password-reset:ip:{_client_identity(request)}",
            f"password-reset:email:{payload.email}",
        ],
        attempts=EMAIL_ACTION_LIMIT,
        window=EMAIL_ACTION_WINDOW,
    )
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email))
    if user is not None:
        email_status = db.get(UserEmailStatus, user.id)
        credential = db.get(UserCredential, user.id)
        if email_status is not None and email_status.verified_at is not None and credential is not None:
            token = create_action_token(
                db,
                user.id,
                "password_reset",
                PASSWORD_RESET_DURATION,
            )
            db.commit()
            link = _auth_email_link("reset-password", token)
            try:
                send_auth_email(
                    user.email,
                    "Reset your PowerWise AI password",
                    f"Reset your password by opening this link within one hour:\n\n{link}\n",
                )
            except EmailDeliveryError:
                logger.exception("Could not send password reset email.")
    return {"status": "if_account_exists_password_reset_email_was_sent"}


@router.post(
    "/auth/password-reset/confirm",
    response_model=AuthMessageResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(
        db,
        [f"password-reset-confirm:ip:{_client_identity(request)}"],
        attempts=TOKEN_ACTION_LIMIT,
        window=LOGIN_WINDOW,
    )
    now = datetime.now(timezone.utc)
    user_id = db.scalar(
        delete(AuthActionToken)
        .where(
            AuthActionToken.token_hash == hash_session_token(payload.token),
            AuthActionToken.purpose == "password_reset",
            AuthActionToken.expires_at > now,
        )
        .returning(AuthActionToken.user_id)
    )
    credential = db.get(UserCredential, user_id) if user_id is not None else None
    if credential is None:
        db.rollback()
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired.")

    credential.password_hash = hash_password(payload.password)
    db.execute(
        delete(AuthActionToken).where(
            AuthActionToken.user_id == user_id,
            AuthActionToken.purpose == "password_reset",
        )
    )
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))
    db.commit()
    return {"status": "password_reset"}


@router.post(
    "/auth/logout",
    dependencies=[Depends(require_trusted_origin)],
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        session = db.scalar(
            select(UserSession).where(
                UserSession.token_hash == hash_session_token(token)
            )
        )
        if session is not None:
            db.delete(session)
            db.commit()
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/api",
        httponly=True,
        secure=get_settings().auth_cookie_secure,
        samesite="lax",
    )
    return {"status": "signed out"}


@router.get("/auth/me", response_model=AuthenticatedUserResponse)
def current_user(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user)
    return _authenticated_user_response(user, household)


@router.get("/analytics/overview", response_model=OverviewResponse)
def overview(
    days: int = Query(default=30, ge=7, le=90),
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    result = build_overview(db, household.id, days)
    if result is None:
        raise HTTPException(status_code=404, detail="Household not found.")
    return result


@router.get("/analytics/consumption", response_model=ConsumptionResponse)
def consumption(
    days: int = Query(default=30, ge=7, le=90),
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days - 1)
    daily, count = get_daily_consumption(db, household.id, start_date, end_date)
    return {"household_id": household.id, "days": days, "readings_count": count, "daily": daily}


@router.get("/readings", response_model=list[ReadingResponse])
def readings(
    household_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=30, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    return db.scalars(
        select(MeterReading)
        .where(MeterReading.household_id == household.id)
        .order_by(MeterReading.timestamp.desc())
        .limit(limit)
    ).all()


@router.post(
    "/readings",
    response_model=ReadingResponse,
    status_code=201,
    dependencies=[Depends(require_trusted_origin)],
)
def create_reading(
    payload: ReadingCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, payload.household_id)
    reading = MeterReading(
        household_id=household.id,
        timestamp=payload.timestamp,
        consumption_kwh=payload.consumption_kwh,
        source="manual",
    )
    db.add(reading)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="A reading already exists for this household and timestamp.") from error
    db.refresh(reading)
    return reading


@router.post(
    "/readings/upload/preview",
    response_model=CsvPreviewResponse,
    dependencies=[Depends(require_trusted_origin)],
)
async def preview_csv(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user)
    content = await _read_csv(file)
    try:
        result = parse_csv(content, default_household_id=household.id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    accepted = _classify_csv_rows(db, result, household.id)
    return {
        "valid_count": len(accepted),
        "invalid_rows": result["invalid_rows"],
        "duplicate_rows": result["duplicate_rows"],
        "preview": accepted[:10],
    }


@router.post(
    "/readings/upload",
    response_model=CsvImportResponse,
    dependencies=[Depends(require_trusted_origin)],
)
async def upload_csv(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user)
    content = await _read_csv(file)
    try:
        result = parse_csv(content, default_household_id=household.id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    accepted = _classify_csv_rows(db, result, household.id)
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


@router.get("/anomalies", response_model=AnomalyReport)
def anomalies(
    days: int = Query(default=90, ge=7, le=90),
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    return analyze_household(db, household.id, days)


@router.post(
    "/anomalies/detect",
    response_model=AnomalyReport,
    dependencies=[Depends(require_trusted_origin)],
)
def detect_anomalies(
    days: int = Query(default=90, ge=7, le=90),
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    return analyze_household(db, household.id, days)


@router.get("/recommendations", response_model=RecommendationsResponse)
def recommendations(
    days: int = Query(default=30, ge=7, le=90),
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    result = build_recommendations(db, household.id, days)
    if result is None:
        raise HTTPException(status_code=404, detail="Household not found.")
    return result


@router.get("/reports/energy.csv")
def energy_report(
    days: int = Query(default=30, ge=7, le=90),
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    household_id = household.id
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days - 1)
    overview_result = build_overview(db, household_id, days, end_date=end_date)
    if overview_result is None:
        raise HTTPException(status_code=404, detail="Household not found.")

    start = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    readings = db.scalars(
        select(MeterReading).where(
            MeterReading.household_id == household_id,
            MeterReading.timestamp >= start,
            MeterReading.timestamp < end,
        )
    ).all()
    daily_totals: dict[str, float] = defaultdict(float)
    daily_counts: dict[str, int] = defaultdict(int)
    for reading in readings:
        timestamp = reading.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        reading_day = timestamp.astimezone(timezone.utc).date().isoformat()
        daily_totals[reading_day] += reading.consumption_kwh
        daily_counts[reading_day] += 1

    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "record_type",
            "household_id",
            "household_name",
            "period_days",
            "date",
            "consumption_kwh",
            "reading_count",
            "total_consumption_kwh",
            "average_daily_kwh",
            "previous_period_kwh",
            "change_percent",
        ]
    )
    writer.writerow(
        [
            "summary",
            household_id,
            overview_result["household_name"],
            days,
            "",
            "",
            overview_result["reading_count"],
            overview_result["total_consumption_kwh"],
            overview_result["average_daily_kwh"],
            overview_result["previous_period_kwh"],
            overview_result["change_percent"] if overview_result["change_percent"] is not None else "",
        ]
    )
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        day_key = day.isoformat()
        reading_count = daily_counts[day_key]
        writer.writerow(
            [
                "daily",
                household_id,
                overview_result["household_name"],
                days,
                day_key,
                round(daily_totals[day_key], 2) if reading_count else "",
                reading_count,
                "",
                "",
                "",
                "",
            ]
        )

    filename = f"powerwise-energy-report-{days}-days.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/tariff", response_model=TariffResponse)
def tariff_settings(
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    return _serialize_tariff(household.id, get_tariff(db, household.id))


@router.put(
    "/tariff",
    response_model=TariffResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def update_tariff(
    payload: TariffUpdate,
    household_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, household_id)
    try:
        tariff = save_tariff(db, household.id, payload)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Tariff settings changed concurrently; reload and try again.",
        ) from error
    return _serialize_tariff(household.id, tariff)


@router.post(
    "/forecast",
    response_model=ForecastResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def forecast(
    payload: ForecastRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, payload.household_id)
    tariff = get_tariff(db, household.id)
    if tariff is None:
        raise HTTPException(
            status_code=409,
            detail="Configure the household electricity tariff before requesting a bill forecast.",
        )
    try:
        return calculate_forecast(
            db,
            household.id,
            rate_per_kwh=tariff.rate_per_kwh,
            fixed_charge=tariff.fixed_charge,
            additional_charges=tariff.additional_charges,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post(
    "/simulator/calculate",
    response_model=SimulatorResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def simulator(
    payload: SimulatorRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    household = _household_for_user(db, user, payload.household_id)
    tariff = get_tariff(db, household.id)
    if tariff is None:
        raise HTTPException(
            status_code=409,
            detail="Configure the household electricity tariff before calculating estimated costs.",
        )
    return calculate_simulation(
        payload.model_copy(update={"household_id": household.id}),
        tariff.rate_per_kwh,
    )
