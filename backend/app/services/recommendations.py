from datetime import date

from sqlalchemy.orm import Session

from app.services.analytics import build_overview
from app.services.anomaly_detection import analyze_household

MIN_COMPARISON_CHANGE_PERCENT = 10.0
MIN_READINGS_FOR_CONFIDENT_TREND = 7


def build_recommendations(
    db: Session,
    household_id: int,
    days: int,
    *,
    today: date | None = None,
) -> dict | None:
    overview = build_overview(db, household_id, days, end_date=today)
    if overview is None:
        return None

    recommendations = []
    reading_count = overview["reading_count"]
    change_percent = overview["change_percent"]

    if reading_count == 0:
        recommendations.append(
            {
                "id": "start-reading-history",
                "title": "Start a meter-reading history",
                "description": "There are no recorded readings in this period, so usage trends cannot be compared.",
                "action": "Add a meter reading or import a CSV to build a household-specific baseline.",
                "evidence": f"0 readings in the selected {days}-day period.",
                "priority": "low",
                "category": "data_quality",
            }
        )
    elif change_percent is None:
        recommendations.append(
            {
                "id": "build-comparison-baseline",
                "title": "Build a comparison baseline",
                "description": "There is not enough previous-period usage to describe a change reliably.",
                "action": "Continue recording readings so the next period can be compared with this one.",
                "evidence": f"{reading_count} readings in the current period; no previous-period consumption was recorded.",
                "priority": "low",
                "category": "data_quality",
            }
        )
    elif change_percent >= MIN_COMPARISON_CHANGE_PERCENT:
        priority = "high" if change_percent >= 25 else "medium"
        recommendations.append(
            {
                "id": "review-increased-usage",
                "title": "Review the increase in electricity use",
                "description": f"Recorded consumption is {change_percent:.1f}% higher than the preceding {days}-day period.",
                "action": "Compare appliance use, occupancy, and meter records across the two periods to find what changed.",
                "evidence": (
                    f"{overview['total_consumption_kwh']:.2f} kWh this period versus "
                    f"{overview['previous_period_kwh']:.2f} kWh previously."
                ),
                "priority": priority,
                "category": "usage",
            }
        )
    elif change_percent <= -MIN_COMPARISON_CHANGE_PERCENT:
        recommendations.append(
            {
                "id": "maintain-lower-usage",
                "title": "Keep the lower-use pattern going",
                "description": f"Recorded consumption is {abs(change_percent):.1f}% lower than the preceding {days}-day period.",
                "action": "Review what changed and keep any practical routines that fit your household.",
                "evidence": (
                    f"{overview['total_consumption_kwh']:.2f} kWh this period versus "
                    f"{overview['previous_period_kwh']:.2f} kWh previously."
                ),
                "priority": "low",
                "category": "usage",
            }
        )
    else:
        recommendations.append(
            {
                "id": "continue-tracking",
                "title": "Continue tracking household use",
                "description": "Recorded consumption is within 10% of the preceding period.",
                "action": "Keep recording readings to see whether this pattern continues.",
                "evidence": f"{change_percent:+.1f}% change over the selected {days}-day periods.",
                "priority": "low",
                "category": "usage",
            }
        )

    if 0 < reading_count < MIN_READINGS_FOR_CONFIDENT_TREND:
        recommendations.append(
            {
                "id": "record-more-readings",
                "title": "Record readings more regularly",
                "description": "A small number of readings makes period comparisons less representative.",
                "action": "Add readings at a consistent interval before relying on longer-term trends.",
                "evidence": f"{reading_count} readings are available in the selected {days}-day period.",
                "priority": "low",
                "category": "data_quality",
            }
        )

    anomaly_report = analyze_household(db, household_id, days, today=today)
    if anomaly_report["anomalies"]:
        anomaly = max(
            anomaly_report["anomalies"],
            key=lambda item: abs(item.deviation_percent),
        )
        recommendations.append(
            {
                "id": f"review-unusual-reading-{anomaly.date}",
                "title": f"Review the unusual reading from {anomaly.date}",
                "description": anomaly.explanation,
                "action": anomaly.suggested_action,
                "evidence": (
                    f"{anomaly.actual_consumption_kwh:.2f} kWh observed versus "
                    f"{anomaly.expected_consumption_kwh:.2f} kWh expected."
                ),
                "priority": anomaly.severity,
                "category": "anomaly",
            }
        )

    return {
        "household_id": household_id,
        "lookback_days": days,
        "method": "local_rules",
        "recommendations": recommendations,
        "disclaimer": (
            "Suggestions are computed locally from recorded meter data. They are informational, "
            "not a diagnosis, and do not guarantee bill reductions or savings."
        ),
    }
