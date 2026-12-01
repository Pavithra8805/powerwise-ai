import type {
  CsvImportResult,
  CsvPreview,
  MeterReading,
  Overview,
} from "@/types/energy";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ??
  "http://localhost:8000/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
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
    throw new Error(body?.detail ?? `Request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export const api = {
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
};
