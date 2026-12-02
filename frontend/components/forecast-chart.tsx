"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ForecastDay } from "@/types/energy";

function formatDay(value: string) {
  return new Date(`${value}T12:00:00`).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}

export function ForecastChart({ data }: { data: ForecastDay[] }) {
  return (
    <div className="h-[280px] w-full" role="img" aria-label="Measured and forecast monthly consumption chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 12, right: 12, left: -18, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="#e9edf3" strokeDasharray="4 4" />
          <XAxis
            dataKey="date"
            tickFormatter={formatDay}
            tickLine={false}
            axisLine={false}
            minTickGap={24}
            tick={{ fill: "#718096", fontSize: 11 }}
          />
          <YAxis
            tickLine={false}
            axisLine={false}
            tick={{ fill: "#718096", fontSize: 11 }}
            width={40}
            unit=" kWh"
          />
          <Tooltip
            labelFormatter={(label) => new Date(`${label}T12:00:00`).toLocaleDateString(undefined, {
              weekday: "short",
              month: "short",
              day: "numeric",
            })}
            formatter={(value, name) => [
              value === null || value === undefined ? "—" : `${Number(value).toFixed(2)} kWh`,
              name === "actual_consumption_kwh" ? "Measured" : "Forecast",
            ]}
            contentStyle={{
              borderRadius: 12,
              border: "1px solid #e7ebf1",
              boxShadow: "0 8px 24px rgba(15, 23, 42, .08)",
            }}
          />
          <Line
            type="monotone"
            dataKey="actual_consumption_kwh"
            name="Measured"
            stroke="#2563eb"
            strokeWidth={2.5}
            dot={{ r: 2, fill: "#2563eb" }}
            connectNulls
          />
          <Line
            type="monotone"
            dataKey="forecast_consumption_kwh"
            name="Forecast"
            stroke="#d97706"
            strokeWidth={2.5}
            strokeDasharray="6 4"
            dot={false}
            connectNulls
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
