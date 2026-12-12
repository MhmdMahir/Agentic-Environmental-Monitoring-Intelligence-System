export type Summary = Record<"locations" | "devices" | "sensors" | "readings", number>
export type Location = { location_id: number; location_name: string; latest_reading: string | null }
export type Sensor = Location & {
  sensor_id: number
  sensor_type: string
  sensor_name: string
  device_name: string
  device_id: number
  unit: string | null
  first_reading: string | null
  reading_count: number
}
export type Reading = {
  sensor_id: number
  reading_id: string
  recorded_at: string
  value: number
  unit: string | null
  quality_status: string | null
  timeframe: string | null
}
export type History = { readings: Reading[] }

async function request<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch('/monitoring/' + path, { signal, credentials: 'same-origin' })
  if (!response.ok) {
    if (response.status === 401) throw Error('Session expired. Sign in again.')
    if (response.status === 403) throw Error('Monitoring requires an organization admin and a company mapping.')
    const body = await response.json().catch(() => null)
    throw Error(typeof body?.detail === 'string' ? body.detail : 'Could not load monitoring data. Check your filters and connection.')
  }
  return response.json()
}

export const monitoringService = {
  async catalog(signal: AbortSignal) {
    const [summary, locations, sensors] = await Promise.all([
      request<Summary>('summary', signal), request<Location[]>('locations', signal), request<Sensor[]>('sensors', signal),
    ])
    return { summary, locations, sensors }
  },
  history: (query: string, signal: AbortSignal) => request<History>('history?' + query, signal),
}
export type Catalog = Awaited<ReturnType<typeof monitoringService.catalog>>
