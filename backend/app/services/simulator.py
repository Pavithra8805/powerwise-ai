from app.schemas import SimulatorRequest


def calculate_simulation(request: SimulatorRequest, rate_per_kwh: float) -> dict:
    appliance_results = []
    current_total = 0.0
    simulated_total = 0.0
    for appliance in request.appliances:
        daily_factor = appliance.power_rating_watts * appliance.quantity * request.days_per_month / 1000
        current = daily_factor * appliance.current_hours_per_day
        simulated = daily_factor * appliance.simulated_hours_per_day
        current_total += current
        simulated_total += simulated
        appliance_results.append(
            {
                "name": appliance.name,
                "current_consumption_kwh": round(current, 2),
                "simulated_consumption_kwh": round(simulated, 2),
                "consumption_difference_kwh": round(current - simulated, 2),
            }
        )

    consumption_savings = current_total - simulated_total
    return {
        "household_id": request.household_id,
        "days_per_month": request.days_per_month,
        "rate_per_kwh": rate_per_kwh,
        "current_consumption_kwh": round(current_total, 2),
        "simulated_consumption_kwh": round(simulated_total, 2),
        "consumption_savings_kwh": round(consumption_savings, 2),
        "current_estimated_cost": round(current_total * rate_per_kwh, 2),
        "simulated_estimated_cost": round(simulated_total * rate_per_kwh, 2),
        "estimated_cost_savings": round(consumption_savings * rate_per_kwh, 2),
        "appliances": appliance_results,
        "disclaimer": (
            "Simulation uses the appliance ratings and usage assumptions you entered; "
            "results are estimates, not measured savings."
        ),
    }
