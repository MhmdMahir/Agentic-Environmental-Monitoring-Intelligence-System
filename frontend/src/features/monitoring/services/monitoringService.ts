
export type Location = {
  location_id: number;
  location_name: string;
  sensor_count: number;
};

export type Sensor = {
  sensor_id: number;
  sensor_type: string;
  unit: string | null;
  reading_count: number;
};

export type Reading = {
  recorded_at: string;
  value: number;
  unit: string | null;
};

export type ReadingResponse = {
  latest_recorded_at: string | null;
  readings: Reading[];
};

export type Summary = {
  locations: number;
  devices: number;
  sensors: number;
  readings: number;
};

async function request<T>(url: string): Promise<T> {
  const response = await fetch(url, {
    credentials: "same-origin",
  });

  if (!response.ok) {
    throw new Error(`API request failed: ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export const monitoringService = {
  summary: () =>
    request<Summary>("/monitoring/summary"),

  locations: () =>
    request<Location[]>("/monitoring/locations"),

  sensors: (locationId: number) =>
    request<Sensor[]>(
      `/monitoring/sensors?location_id=${locationId}`
    ),

  readings: (sensorId: number, hours: number) =>
    request<ReadingResponse>(
      `/monitoring/readings?sensor_id=${sensorId}&hours=${hours}`
    ),
};

export type SensorSeries = {
  sensor: Sensor;
  history: ReadingResponse;
};

export const MAIN_PARAMETERS = [
  "pm1",
  "pm25",
  "temperature",
  "relativehumidity",
] as const;

export type MainParameter =
  (typeof MAIN_PARAMETERS)[number];

// Fetch multiple parameter histories for one location.
export async function getLocationSeries(
  locationId: number,
  hours: number
): Promise<SensorSeries[]> {
  const sensors =
    await monitoringService.sensors(locationId);

  const selected = MAIN_PARAMETERS.flatMap(
    (parameter) => {
      const sensor = sensors.find(
        (s) =>
          s.sensor_type.toLowerCase() === parameter &&
          s.reading_count > 0
      );

      return sensor ? [sensor] : [];
    }
  );

  return Promise.all(
    selected.map(async (sensor) => ({
      sensor,
      history: await monitoringService.readings(
        sensor.sensor_id,
        hours
      ),
    }))
  );
}

// Fetch the same parameter across many stations.
export async function getComparisonSeries(
  locations: Location[],
  parameter: MainParameter,
  hours: number
) {
  const results = await Promise.all(
    locations.map(async (location) => {
      const sensors =
        await monitoringService.sensors(
          location.location_id
        );

      const sensor = sensors.find(
        (s) =>
          s.sensor_type.toLowerCase() === parameter &&
          s.reading_count > 0
      );

      if (!sensor) return null;

      const history = await monitoringService.readings(
        sensor.sensor_id,
        hours
      );

      return {
        location,
        sensor,
        history,
      };
    })
  );

  return results.filter(
    (result): result is NonNullable<typeof result> =>
      result !== null
  );
}
