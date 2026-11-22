import { useEffect, useId, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Skeleton } from "@/components/ui/skeleton";
import { formatMYT } from "./SensorTrendChart";
import {
  monitoringService,
  type ReadingResponse,
} from "../services/monitoringService";

const HOUR = 3_600_000;
const DAY = 24 * HOUR;
const MYT_OFFSET = 8 * HOUR;
const number = new Intl.NumberFormat("en-MY", { maximumFractionDigits: 2 });
const dayLabel = new Intl.DateTimeFormat("en-MY", {
  day: "numeric",
  month: "short",
  timeZone: "Asia/Kuala_Lumpur",
});
const hourLabel = new Intl.DateTimeFormat("en-MY", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Asia/Kuala_Lumpur",
});
const axisStyle = { fill: "var(--muted-foreground)", fontSize: 12 };
const tooltipStyle = {
  background: "var(--popover)",
  border: "1px solid var(--border)",
  borderRadius: "var(--radius)",
  color: "var(--popover-foreground)",
};
const card = "min-w-0 rounded-xl border bg-zinc-50 p-4 dark:bg-card";

function localMidnight(timestamp: number) {
  return Math.floor((timestamp + MYT_OFFSET) / DAY) * DAY - MYT_OFFSET;
}

export default function MonitoringHistory({
  sensorId,
  label,
  unit,
  hours,
}: {
  sensorId: number;
  label: string;
  unit: string;
  hours: number;
}) {
  const [history, setHistory] = useState<ReadingResponse>();
  const [error, setError] = useState(false);
  const gradient = useId();

  useEffect(() => {
    let active = true;
    let timer: number | undefined;

    async function load() {
      try {
        const result = await monitoringService.readings(sensorId, hours);
        if (active) {
          setHistory(result);
          setError(false);
        }
      } catch {
        if (active) setError(true);
      } finally {
        if (active) timer = window.setTimeout(load, 60_000);
      }
    }

    void load();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [sensorId, hours]);

  const { points, days, count, latest, average, peak } = useMemo(() => {
    const readings = (history?.readings ?? [])
      .map(({ recorded_at, value }) => ({ time: Date.parse(recorded_at), value }))
      .filter(({ time, value }) => Number.isFinite(time) && Number.isFinite(value))
      .sort((a, b) => a.time - b.time);

    const latest = readings.at(-1);
    const points: { time: number; value: number | null }[] = [];
    const dailyCounts = new Map<number, number>();
    let total = 0;
    let peak = -Infinity;

    for (const reading of readings) {
      const previous = points.at(-1);
      if (previous && reading.time - previous.time > 1.5 * HOUR) {
        points.push({ time: previous.time + HOUR, value: null });
      }
      points.push(reading);
      const day = localMidnight(reading.time);
      dailyCounts.set(day, (dailyCounts.get(day) ?? 0) + 1);
      total += reading.value;
      peak = Math.max(peak, reading.value);
    }

    const days: { time: number; count: number }[] = [];
    if (latest) {
      const firstDay = localMidnight(latest.time - (hours - 1) * HOUR);
      for (let time = firstDay; time <= latest.time; time += DAY) {
        days.push({ time, count: dailyCounts.get(time) ?? 0 });
      }
    }

    return {
      points,
      days,
      count: readings.length,
      latest,
      average: total / readings.length,
      peak,
    };
  }, [history, hours]);

  const displayValue = (value: number) =>
    [number.format(value), unit].filter(Boolean).join(" ");

  return (
    <div className="space-y-4" aria-busy={!history && !error}>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {history ? "Refresh failed. Showing the last loaded readings." : "Could not load readings."}
          {" "}The dashboard retries automatically.
        </p>
      )}
      {!history && !error && (
        <Skeleton aria-label="Loading sensor readings" className="h-80 rounded-xl" />
      )}
      {history && !latest && (
        <p role="status" className={card}>No hourly measurements for this sensor.</p>
      )}
      {latest && (
        <>
          <dl className="grid grid-cols-2 gap-3 xl:grid-cols-4">
            {[
              ["Latest reading", displayValue(latest.value)],
              ["Period average", displayValue(average)],
              ["Period peak", displayValue(peak)],
              ["Hourly readings", number.format(count)],
            ].map(([name, value]) => (
              <div key={name} className={card}>
                <dt className="text-sm text-muted-foreground">{name}</dt>
                <dd className="mt-2 text-xl font-medium tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>

          <section className={card}>
            <h3 className="text-lg font-medium">Hourly {label}{unit ? ` (${unit})` : ""}</h3>
            <p className="text-sm text-muted-foreground">
              Last reading {formatMYT(latest.time)} MYT · dashed line shows the period average
            </p>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={points} accessibilityLayer margin={{ right: 16, top: 8 }}>
                  <defs>
                    <linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--status-processing)" stopOpacity={0.28} />
                      <stop offset="100%" stopColor="var(--status-processing)" stopOpacity={0.04} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--border)" vertical={false} />
                  <XAxis dataKey="time" type="number" scale="time"
                    domain={["dataMin", "dataMax"]} tick={axisStyle} minTickGap={28}
                    tickFormatter={value => (hours === 24 ? hourLabel : dayLabel).format(value)} />
                  <YAxis width={48} tick={axisStyle} domain={["auto", "auto"]} />
                  <Tooltip contentStyle={tooltipStyle}
                    labelFormatter={value => `${formatMYT(Number(value))} MYT`}
                    formatter={value => [displayValue(Number(value)), label]} />
                  <ReferenceLine y={average} stroke="var(--muted-foreground)" strokeDasharray="5 4" />
                  <Area dataKey="value" type="linear" stroke="var(--status-processing)"
                    fill={`url(#${gradient})`} strokeWidth={2}
                    dot={count === 1} connectNulls={false} isAnimationActive={false} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className={card}>
            <h3 className="text-lg font-medium">Readings by day</h3>
            <p className="text-sm text-muted-foreground">
              Hourly samples per calendar day in MYT. The selected window can start or end partway through a day.
            </p>
            <div className="mt-4 h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={days} accessibilityLayer margin={{ right: 16, top: 8 }}>
                  <CartesianGrid stroke="var(--border)" vertical={false} />
                  <XAxis dataKey="time" tick={axisStyle} minTickGap={24}
                    tickFormatter={value => dayLabel.format(value)} />
                  <YAxis width={40} allowDecimals={false} tick={axisStyle} />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--muted-foreground)", opacity: 0.1 }}
                    labelFormatter={value => dayLabel.format(Number(value))} />
                  <Bar dataKey="count" name="Hourly readings" fill="var(--status-processing)"
                    radius={[4, 4, 0, 0]} maxBarSize={32} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
