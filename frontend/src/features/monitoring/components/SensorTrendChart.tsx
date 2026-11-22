import { useMemo } from "react";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { Reading } from "../services/monitoringService";

type SensorTrendChartProps = {
  title: string;
  unit: string;
  readings: Reading[];
};

type TrendPoint = {
  timestamp: number;
  value: number;
};

export function formatMYT(value: string | number | Date): string {
  const date = value instanceof Date ? value : new Date(value);

  if (Number.isNaN(date.getTime())) return "Unknown time";

  return date.toLocaleString("en-MY", {
    timeZone: "Asia/Kuala_Lumpur",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function getFreshness(recordedAt: string | null): {
  label: string;
  age: string;
  color: string;
} {
  if (!recordedAt) {
    return {
      label: "No data",
      age: "No measurement",
      color: "text-muted-foreground",
    };
  }

  const recordedTime = new Date(recordedAt).getTime();

  if (!Number.isFinite(recordedTime)) {
    return {
      label: "Unknown",
      age: "Invalid timestamp",
      color: "text-muted-foreground",
    };
  }

  const ageMinutes = Math.max(
    0,
    Math.round((Date.now() - recordedTime) / 60000)
  );
  const age =
    ageMinutes < 60
      ? `${ageMinutes}m ago`
      : `${Math.floor(ageMinutes / 60)}h ${ageMinutes % 60}m ago`;

  if (ageMinutes <= 90) {
    return { label: "Fresh", age, color: "text-green-600" };
  }

  if (ageMinutes <= 360) {
    return { label: "Delayed", age, color: "text-amber-600" };
  }

  return { label: "Stale", age, color: "text-red-600" };
}

export default function SensorTrendChart({
  title,
  unit,
  readings,
}: SensorTrendChartProps) {
  const data = useMemo<TrendPoint[]>(
    () =>
      readings
        .map((reading) => ({
          timestamp: new Date(reading.recorded_at).getTime(),
          value: reading.value,
        }))
        .filter(
          (point) =>
            Number.isFinite(point.timestamp) &&
            Number.isFinite(point.value)
        )
        .sort((a, b) => a.timestamp - b.timestamp),
    [readings]
  );

  return (
    <section className="h-72 rounded-xl border bg-card p-4">
      {data.length === 0 ? (
        <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
          No {title.toLowerCase()} data available.
        </div>
      ) : (
        <ResponsiveContainer width="100%" height="100%">
          <LineChart
            data={data}
            margin={{ top: 8, right: 8, bottom: 8, left: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis
              dataKey="timestamp"
              type="number"
              scale="time"
              domain={["dataMin", "dataMax"]}
              tickFormatter={(value) =>
                new Date(Number(value)).toLocaleDateString("en-MY", {
                  timeZone: "Asia/Kuala_Lumpur",
                })
              }
              minTickGap={24}
            />
            <YAxis width={52} />
            <Tooltip
              labelFormatter={(value) => formatMYT(Number(value))}
              formatter={(value) => [
                `${Number(value).toFixed(2)} ${unit}`,
                title,
              ]}
            />
            <Line
              type="monotone"
              dataKey="value"
              name={title}
              stroke="#2563eb"
              strokeWidth={2}
              dot={false}
              connectNulls={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </section>
  );
}
