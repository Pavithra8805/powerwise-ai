import type {
  CsvImportResult,
  CsvPreview,
  AnomalyReport,
  ApplianceInput,
  AuthenticatedUser,
  Forecast,
  MeterReading,
  Overview,
  RecommendationsResponse,
  Simulation,
  Tariff,
} from "@/types/energy";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ??
  "http://localhost:8000/api";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...init?.headers,
      },
      cache: "no-store",
    });
  } catch {
    throw new Error(
      `Could not connect to the PowerWise API at ${API_BASE}. Start the backend and try again.`,
    );
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as
      | { detail?: string }
      | null;
    throw new ApiError(body?.detail ?? `Request failed (${response.status}).`, response.status);
  }
  return response.json() as Promise<T>;
}

export const api = {
  currentUser() {
    return request<AuthenticatedUser>("/auth/me");
  },
  register(values: {
    name: string;
    email: string;
    password: string;
    household_name: string;
  }) {
    return request<{ status: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify(values),
    });
  },
  login(email: string, password: string) {
    return request<AuthenticatedUser>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  verifyEmail(token: string) {
    return request<{ status: string }>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
  },
  resendVerification(email: string) {
    return request<{ status: string }>("/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  requestPasswordReset(email: string) {
    return request<{ status: string }>("/auth/password-reset/request", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  confirmPasswordReset(token: string, password: string) {
    return request<{ status: string }>("/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token, password }),
    });
  },
  logout() {
    return request<{ status: string }>("/auth/logout", { method: "POST" });
  },
  overview(days: number) {
    return request<Overview>(`/analytics/overview?days=${days}`);
  },
  readings(limit = 12) {
    return request<MeterReading[]>(`/readings?limit=${limit}`);
  },
  addReading(timestamp: string, consumption_kwh: number) {
    return request<MeterReading>("/readings", {
      method: "POST",
      body: JSON.stringify({ timestamp, consumption_kwh }),
    });
  },
  previewCsv(file: File) {
    const form = new FormData();
    form.append("file", file);
    return request<CsvPreview>("/readings/upload/preview", {
      method: "POST",
      body: form,
    });
  },
  importCsv(file: File) {
    const form = new FormData();
    form.append("file", file);
    return request<CsvImportResult>("/readings/upload", {
      method: "POST",
      body: form,
    });
  },
  anomalies(days = 90, detect = false) {
    const path = detect ? "/anomalies/detect" : "/anomalies";
    return request<AnomalyReport>(`${path}?days=${days}`);
  },
  recommendations(days = 30) {
    return request<RecommendationsResponse>(`/recommendations?days=${days}`);
  },
  energyReportUrl(days = 30) {
    return `${API_BASE}/reports/energy.csv?days=${days}`;
  },
  tariff() {
    return request<Tariff>("/tariff");
  },
  saveTariff(values: {
    rate_per_kwh: number;
    fixed_charge: number;
    additional_charges: number;
  }) {
    return request<Tariff>("/tariff", {
      method: "PUT",
      body: JSON.stringify(values),
    });
  },
  forecast() {
    return request<Forecast>("/forecast", {
      method: "POST",
      body: JSON.stringify({}),
    });
  },
  simulate(
    appliances: ApplianceInput[],
    days_per_month: number,
  ) {
    return request<Simulation>("/simulator/calculate", {
      method: "POST",
      body: JSON.stringify({
        days_per_month,
        appliances,
      }),
    });
  },
};
