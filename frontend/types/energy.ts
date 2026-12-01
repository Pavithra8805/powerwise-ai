export type DailyConsumption = {
  date: string;
  consumption_kwh: number;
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
