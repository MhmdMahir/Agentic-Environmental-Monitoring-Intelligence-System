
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
