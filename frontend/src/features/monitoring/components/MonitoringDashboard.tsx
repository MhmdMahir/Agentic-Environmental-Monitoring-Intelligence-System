import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ArrowsCounterClockwiseIcon,
  FileIcon,
  HomeIcon,
  LinkIcon,
  TimelineCheckIcon,
} from "@/components/watermelon/tallie-dashboard/components/tallie/icons";

import MonitoringHistory from "./MonitoringHistory";
import {
  monitoringService,
  type Location,
  type Sensor,
  type Summary,
} from "../services/monitoringService";

const metrics = [
  { key: "locations", label: "Stations", Icon: HomeIcon },
  { key: "devices", label: "Devices", Icon: LinkIcon },
  { key: "sensors", label: "Sensors", Icon: TimelineCheckIcon },
  { key: "readings", label: "Stored readings", Icon: FileIcon },
] as const;

const parameterLabels: Record<string, string> = {
  pm1: "PM₁",
  pm25: "PM₂.₅",
  temperature: "Temperature",
  relativehumidity: "Relative humidity",
  um003: "Particles ≥ 0.3 µm",
};

const selectClass =
  "h-10 w-full rounded-lg border border-input bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50";

function sensorLabel(sensor: Sensor) {
  return parameterLabels[sensor.sensor_type.toLowerCase()] ?? sensor.sensor_type;
}

function sensorUnit(sensor: Sensor) {
  return sensor.unit === "c" ? "°C" : sensor.unit ?? "";
}

function StationHistory({
  locationId,
  hours,
  onHoursChange,
}: {
  locationId: number;
  hours: number;
  onHoursChange: (hours: number) => void;
}) {
  const [sensors, setSensors] = useState<Sensor[]>();
  const [sensorId, setSensorId] = useState<number>();
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    monitoringService.sensors(locationId)
      .then(items => {
        if (!active) return;
        const populated = items.filter(sensor => sensor.reading_count > 0);
        const preferred = populated.find(sensor => sensor.sensor_type.toLowerCase() === "pm25");
        setSensors(items);
        setSensorId((preferred ?? populated[0])?.sensor_id);
      })
      .catch(() => {
        if (active) setError(true);
      });

    return () => { active = false; };
  }, [locationId, attempt]);

  const sensor = sensors?.find(item => item.sensor_id === sensorId);

  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="grid gap-2 text-sm font-medium">
          <label htmlFor="monitoring-sensor">Sensor</label>
          <select id="monitoring-sensor" className={selectClass} value={sensorId ?? ""}
            disabled={!sensor} onChange={event => setSensorId(Number(event.target.value))}>
            <option value="" disabled>{sensors ? "No sensors with readings" : "Select sensor"}</option>
            {sensors?.map(item => (
              <option key={item.sensor_id} value={item.sensor_id} disabled={!item.reading_count}>
                {sensorLabel(item)}{sensorUnit(item) ? ` (${sensorUnit(item)})` : ""} · #{item.sensor_id}
              </option>
            ))}
          </select>
        </div>
        <div className="grid gap-2 text-sm font-medium">
          <label htmlFor="monitoring-range">Historical range</label>
          <select id="monitoring-range" className={selectClass} value={hours} disabled={!sensor}
            onChange={event => onHoursChange(Number(event.target.value))}>
            <option value={24}>24 hours</option>
            <option value={168}>7 days</option>
            <option value={720}>30 days</option>
            <option value={1440}>60 days</option>
          </select>
        </div>
      </div>
      {error && (
        <div className="flex flex-wrap items-center gap-3">
          <p role="alert" className="text-sm text-destructive">Could not load sensors for this station.</p>
          <Button variant="outline" size="sm" onClick={() => {
            setError(false);
            setAttempt(attempt + 1);
          }}>
            <ArrowsCounterClockwiseIcon aria-hidden="true" /> Retry
          </Button>
        </div>
      )}
      {!sensors && !error && <Skeleton aria-label="Loading sensors" className="h-80 rounded-xl" />}
      {sensors && !sensor && (
        <p role="status" className="text-sm text-muted-foreground">No measurements for this station.</p>
      )}
      {sensor && (
        <MonitoringHistory key={`${sensor.sensor_id}:${hours}`} sensorId={sensor.sensor_id}
          label={sensorLabel(sensor)} unit={sensorUnit(sensor)} hours={hours} />
      )}
    </>
  );
}

export default function MonitoringDashboard() {
  const [summary, setSummary] = useState<Summary>();
  const [locations, setLocations] = useState<Location[]>();
  const [locationId, setLocationId] = useState<number>();
  const [hours, setHours] = useState(168);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([monitoringService.summary(), monitoringService.locations()])
      .then(([stats, stations]) => {
        if (!active) return;
        setSummary(stats);
        setLocations(stations);
        setLocationId((stations.find(station => station.sensor_count > 0) ?? stations[0])?.location_id);
      })
      .catch(() => {
        if (active) setError(true);
      });

    return () => { active = false; };
  }, [attempt]);

  return (
    <div className="flex flex-col gap-6 px-4 py-6 md:px-8 md:py-10">
      <header>
        <h1 className="font-serif text-3xl leading-snug tracking-tight">Environmental Monitoring</h1>
        <p className="text-sm text-muted-foreground">
          Historical OpenAQ measurements. Each range ends at the selected sensor’s latest stored reading.
        </p>
      </header>

      {error && (
        <div className="flex flex-wrap items-center gap-3">
          <p role="alert" className="text-sm text-destructive">Could not load the OpenAQ dashboard.</p>
          <Button variant="outline" size="sm" onClick={() => {
            setError(false);
            setAttempt(attempt + 1);
          }}>
            <ArrowsCounterClockwiseIcon aria-hidden="true" /> Retry
          </Button>
        </div>
      )}

      <dl className="grid grid-cols-2 gap-3 xl:grid-cols-4" aria-label="OpenAQ network totals">
        {metrics.map(({ key, label, Icon }) => (
          <div key={key} className="rounded-xl border bg-zinc-50 p-4 dark:bg-card">
            <dt className="flex items-center gap-2 text-sm font-medium">
              <Icon aria-hidden="true" className="size-5 shrink-0" />
              {label}
            </dt>
            <dd className="mt-4 text-2xl font-medium tabular-nums">
              {summary ? summary[key].toLocaleString("en-MY") : error ? "—" : (
                <Skeleton aria-label="Loading total" className="h-8 w-20 max-w-full" />
              )}
            </dd>
          </div>
        ))}
      </dl>

      {locations?.length === 0 && (
        <p role="status" className="rounded-xl border bg-zinc-50 p-4 text-sm dark:bg-card">
          No OpenAQ stations are available for your organisation.
        </p>
      )}
      {locationId !== undefined && (
        <section className="space-y-4" aria-labelledby="station-history">
          <h2 id="station-history" className="text-lg font-medium">Station history</h2>
          <div className="grid gap-2 text-sm font-medium">
            <label htmlFor="monitoring-station">Station</label>
            <select id="monitoring-station" className={selectClass} value={locationId}
              onChange={event => setLocationId(Number(event.target.value))}>
              {locations?.map(station => (
                <option key={station.location_id} value={station.location_id}>
                  {station.location_name}
                </option>
              ))}
            </select>
          </div>
          <StationHistory key={locationId} locationId={locationId} hours={hours} onHoursChange={setHours} />
        </section>
      )}
    </div>
  );
}
