export type DailyConsumption = {
  date: string;
  consumption_kwh: number;
};

export type AuthenticatedUser = {
  id: number;
  name: string;
  email: string;
  household_id: number;
  household_name: string;
};

export type Overview = {
  household_id: number;
  household_name: string;
  days: number;
  total_consumption_kwh: number;
  average_daily_kwh: number;
  previous_period_kwh: number;
  change_percent: number | null;
  reading_count: number;
  previous_reading_count: number;
  demo_data: boolean;
  daily: DailyConsumption[];
};

export type MeterReading = {
  id: number;
  household_id: number;
  timestamp: string;
  consumption_kwh: number;
  source: "demo" | "manual" | "csv";
};

export type CsvIssue = {
  row: number;
  reason: string;
};

export type CsvPreview = {
  valid_count: number;
  invalid_rows: CsvIssue[];
  duplicate_rows: CsvIssue[];
  preview: Array<{
    household_id: number;
    timestamp: string;
    consumption_kwh: number;
  }>;
};

export type CsvImportResult = {
  imported_count: number;
  invalid_rows: CsvIssue[];
  duplicate_rows: CsvIssue[];
};

export type Tariff = {
  household_id: number;
  configured: boolean;
  rate_per_kwh: number | null;
  fixed_charge: number | null;
  additional_charges: number | null;
};

export type Anomaly = {
  date: string;
  actual_consumption_kwh: number;
  expected_consumption_kwh: number;
  difference_kwh: number;
  deviation_percent: number;
  severity: "low" | "medium" | "high";
  explanation: string;
  suggested_action: string;
  detection_method: "isolation_forest" | "statistical";
};

export type AnomalyReport = {
  household_id: number;
  lookback_days: number;
  readings_analyzed: number;
  model_used: "isolation_forest" | "statistical";
  anomalies: Anomaly[];
};

export type Recommendation = {
  id: string;
  title: string;
  description: string;
  action: string;
  evidence: string;
  priority: "low" | "medium" | "high";
  category: "usage" | "anomaly" | "data_quality";
};

export type RecommendationsResponse = {
  household_id: number;
  lookback_days: number;
  method: "local_rules";
  recommendations: Recommendation[];
  disclaimer: string;
};

export type ForecastDay = {
  date: string;
  actual_consumption_kwh: number | null;
  forecast_consumption_kwh: number | null;
};

export type Forecast = {
  household_id: number;
  forecast_method: "linear_regression" | "historical_average";
  training_days: number;
  elapsed_days: number;
  remaining_days: number;
  current_period_consumption_kwh: number;
  forecast_additional_consumption_kwh: number;
  predicted_monthly_consumption_kwh: number;
  previous_month_consumption_kwh: number;
  change_percent: number | null;
  estimated_monthly_bill: number;
  rate_per_kwh: number;
  fixed_charge: number;
  additional_charges: number;
  disclaimer: string;
  daily: ForecastDay[];
};

export type ApplianceInput = {
  name: string;
  power_rating_watts: number;
  quantity: number;
  current_hours_per_day: number;
  simulated_hours_per_day: number;
};

export type ApplianceResult = {
  name: string;
  current_consumption_kwh: number;
  simulated_consumption_kwh: number;
  consumption_difference_kwh: number;
};

export type Simulation = {
  household_id: number;
  days_per_month: number;
  rate_per_kwh: number;
  current_consumption_kwh: number;
  simulated_consumption_kwh: number;
  consumption_savings_kwh: number;
  current_estimated_cost: number;
  simulated_estimated_cost: number;
  estimated_cost_savings: number;
  appliances: ApplianceResult[];
  disclaimer: string;
};
