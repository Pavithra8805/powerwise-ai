from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import TariffSettings
from app.schemas import TariffUpdate


def get_tariff(db: Session, household_id: int) -> TariffSettings | None:
    return db.scalar(
        select(TariffSettings).where(TariffSettings.household_id == household_id)
    )


def save_tariff(db: Session, household_id: int, values: TariffUpdate) -> TariffSettings:
    tariff = get_tariff(db, household_id)
    if tariff is None:
        tariff = TariffSettings(household_id=household_id, **values.model_dump())
        db.add(tariff)
    else:
        for field, value in values.model_dump().items():
            setattr(tariff, field, value)
    db.commit()
    db.refresh(tariff)
    return tariff
