
import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  monitoringService,
  type Location,
  type Sensor,
  type ReadingResponse,
  type Summary,
} from "../services/monitoringService";

export default function MonitoringDashboard() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [locations, setLocations] = useState<Location[]>([]);
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [locationId, setLocationId] = useState<number | null>(null);
  const [sensorId, setSensorId] = useState<number | null>(null);
  const [hours, setHours] = useState(168);
  const [history, setHistory] = useState<ReadingResponse | null>(null);
  const [error, setError] = useState("");

  // Fetch summary and available locations
  useEffect(() => {
    let active = true;

    Promise.all([
      monitoringService.summary(),
      monitoringService.locations(),
    ])
      .then(([stats, locs]) => {
        if (!active) return;
        setSummary(stats);
        setLocations(locs);
        setLocationId(locs[0]?.location_id ?? null);
      })
      .catch((err) => {
        if (active) setError(String(err));
      });

    return () => { active = false; };
  }, []);

  // Fetch sensors whenever the location changes
  useEffect(() => {
    let active = true;
    setSensors([]);
    setSensorId(null);
    setHistory(null);

    if (locationId === null) return;

    monitoringService.sensors(locationId)
      .then((items) => {
        if (!active) return;
        setSensors(items);
        setSensorId(
          items.find(s => s.reading_count > 0)?.sensor_id ?? null
        );
      })
      .catch((err) => {
        if (active) setError(String(err));
      });

    return () => { active = false; };
  }, [locationId]);

  // Fetch readings and refresh every 60 seconds
  useEffect(() => {
    let active = true;
    setHistory(null);

    if (sensorId === null) return;

    async function refresh() {
      try {
        const data = await monitoringService.readings(
          sensorId as number, hours
        );
        if (active) {
          setHistory(data);
          setError("");
        }
      } catch (err) {
        if (active) setError(String(err));
      }
    }

    void refresh();

    const interval = window.setInterval(
      () => void refresh(), 60000
    );

    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [sensorId, hours]);

  const selectedSensor = sensors.find(
    s => s.sensor_id === sensorId
  );

  const data = (history?.readings ?? []).map(r => ({
    time: new Date(r.recorded_at).getTime(),
    value: r.value,
  }));

  const lastReading = history?.readings.at(-1);

  return (
    <main className="space-y-6 p-6">
      <h1 className="text-3xl font-semibold">
        Environmental Monitoring Dashboard
      </h1>

      {error && (
        <p role="alert" className="text-red-500">
          {error}
        </p>
      )}

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {Object.entries(summary ?? {}).map(([key, value]) => (
          <div key={key} className="rounded-xl border p-4">
            <p className="capitalize text-muted-foreground">
              {key}
            </p>
            <p className="text-2xl font-bold">
              {Number(value).toLocaleString()}
            </p>
          </div>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <label className="space-y-2">
          <span>Location</span>
          <select
            className="w-full rounded border bg-background p-2"
            value={locationId ?? ""}
            onChange={e => setLocationId(Number(e.target.value))}
          >
            <option value="" disabled>Select location</option>
            {locations.map(loc => (
              <option key={loc.location_id} value={loc.location_id}>
                {loc.location_name}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-2">
          <span>Sensor</span>
          <select
            className="w-full rounded border bg-background p-2"
            value={sensorId ?? ""}
            onChange={e => setSensorId(Number(e.target.value))}
          >
            <option value="" disabled>Select sensor</option>
            {sensors.map(sensor => (
              <option
                key={sensor.sensor_id}
                value={sensor.sensor_id}
                disabled={sensor.reading_count === 0}
              >
                {sensor.sensor_type} ({sensor.reading_count} rows)
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-2">
          <span>Historical range</span>
          <select
            className="w-full rounded border bg-background p-2"
            value={hours}
            onChange={e => setHours(Number(e.target.value))}
          >
            <option value={24}>24 hours</option>
            <option value={168}>7 days</option>
            <option value={720}>30 days</option>
            <option value={1440}>60 days</option>
          </select>
        </label>
      </div>

      <section className="rounded-xl border p-5">
        <h2 className="text-xl font-semibold">
          {selectedSensor?.sensor_type ?? "Sensor"} Trend
        </h2>

        <p className="mt-2 text-sm text-muted-foreground">
          Latest stored reading:{" "}
          {lastReading
            ? `${lastReading.value} ${selectedSensor?.unit ?? ""}`
            : "Not available"}
        </p>

        <p className="text-sm text-muted-foreground">
          Last measurement:{" "}
          {history?.latest_recorded_at
            ? new Date(history.latest_recorded_at)
                .toLocaleString("en-MY", {
                  timeZone: "Asia/Kuala_Lumpur",
                })
            : "Not available"}
        </p>

        <div className="mt-5 h-80">
          {data.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  dataKey="time"
                  type="number"
                  scale="time"
                  domain={["dataMin", "dataMax"]}
                  tickFormatter={value =>
                    new Date(Number(value)).toLocaleDateString("en-MY", {
                      timeZone: "Asia/Kuala_Lumpur",
                    })
                  }
                />
                <YAxis />
                <Tooltip
                  labelFormatter={value =>
                    new Date(Number(value)).toLocaleString("en-MY", {
                      timeZone: "Asia/Kuala_Lumpur",
                    })
                  }
                />
                <Line
                  dataKey="value"
                  stroke="#16a34a"
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-muted-foreground">
              No measurements to display.
            </p>
          )}
        </div>
      </section>

      <p className="text-xs text-muted-foreground">
        Source: OpenAQ hourly historical data.
        Refreshes from PostgreSQL every 60 seconds.
      </p>
    </main>
  );
}
