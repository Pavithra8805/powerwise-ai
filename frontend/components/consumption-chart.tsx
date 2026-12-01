"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DailyConsumption } from "@/types/energy";

type ConsumptionChartProps = {
  data: DailyConsumption[];
};

function formatDay(value: string) {
  return new Date(`${value}T12:00:00`).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}

export function ConsumptionChart({ data }: ConsumptionChartProps) {
  return (
    <div className="h-[280px] w-full" role="img" aria-label="Daily electricity consumption chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 12, right: 12, left: -18, bottom: 0 }}>
          <defs>
            <linearGradient id="consumptionFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#2563eb" stopOpacity={0.18} />
              <stop offset="95%" stopColor="#2563eb" stopOpacity={0.01} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#e9edf3" strokeDasharray="4 4" />
          <XAxis
            dataKey="date"
            tickFormatter={formatDay}
            tickLine={false}
            axisLine={false}
            minTickGap={28}
            tick={{ fill: "#718096", fontSize: 11 }}
          />
          <YAxis
            tickLine={false}
            axisLine={false}
            tick={{ fill: "#718096", fontSize: 11 }}
            tickFormatter={(value: number) => `${value}`}
            width={38}
          />
          <Tooltip
            labelFormatter={(label) => new Date(`${label}T12:00:00`).toLocaleDateString(undefined, {
              weekday: "short",
              month: "short",
              day: "numeric",
              year: "numeric",
            })}
            formatter={(value) => [`${Number(value).toFixed(2)} kWh`, "Consumption"]}
            contentStyle={{
              borderRadius: 12,
              border: "1px solid #e7ebf1",
              boxShadow: "0 8px 24px rgba(15, 23, 42, .08)",
            }}
          />
          <Area
            type="monotone"
            dataKey="consumption_kwh"
            name="Consumption"
            stroke="#2563eb"
            strokeWidth={2.5}
            fill="url(#consumptionFill)"
            activeDot={{ r: 5, fill: "#2563eb", stroke: "#fff", strokeWidth: 2 }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
