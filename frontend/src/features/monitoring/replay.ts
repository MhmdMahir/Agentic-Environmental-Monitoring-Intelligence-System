import type { Reading, Sensor } from './services/monitoringService'

// The API sends UTC timestamps with a fixed six-digit fraction. Keep those
// strings as event keys so adjacent sub-millisecond samples stay distinct.
export function prepare(readings: Reading[], sensors: Sensor[]) {
  const times = [...new Set(readings.map(r => r.recorded_at))]
  const groups = new Map<string, Reading[]>()
  for (const row of readings) {
    const key = JSON.stringify([row.sensor_id, row.unit, row.timeframe])
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(row)
  }
  const series = [...groups].map(([key, rows]) => ({
    key, rows, sensor: sensors.find(s => s.sensor_id === rows[0].sensor_id)!,
  }))
  return { times, series }
}

export function snapshot(rows: Reading[], at: string) {
  let min = Infinity, max = -Infinity, sum = 0
  const visible: Reading[] = []
  for (const row of rows) {
    if (row.recorded_at > at) break
    min = Math.min(min, row.value)
    max = Math.max(max, row.value)
    sum += row.value
    visible.push(row)
  }
  // Avoid overflowing the sum when individually finite readings are very large.
  const average = Number.isFinite(sum) ? sum / visible.length :
    visible.reduce((total, row) => total + row.value / visible.length, 0)
  return { visible, min, max, average, latest: visible.at(-1) }
}

// Bound chart work for dense traces. Each bucket contributes its true extrema
// in original order. Playback, statistics and pairing always use every record.
export function trace(rows: Reading[]) {
  if (rows.length <= 800) return rows
  const size = Math.ceil(rows.length / 399)
  const result = [rows[0]]
  for (let i = 1; i < rows.length - 1; i += size) {
    let low = i, high = i
    for (let j = i + 1; j < Math.min(i + size, rows.length - 1); j++) {
      if (rows[j].value < rows[low].value) low = j
      if (rows[j].value > rows[high].value) high = j
    }
    result.push(rows[Math.min(low, high)])
    if (low !== high) result.push(rows[Math.max(low, high)])
  }
  return [...result, rows[rows.length - 1]]
}

function uniqueValues(rows: Reading[]) {
  const values = new Map<string, number | null>()
  for (const row of rows) values.set(row.recorded_at, values.has(row.recorded_at) ? null : row.value)
  return values
}

export function paired(a: Reading[], b: Reading[]) {
  const left = uniqueValues(a)
  const pairs = []
  for (const [time, y] of uniqueValues(b)) {
    const x = left.get(time)
    if (x != null && y != null) pairs.push({ time, x, y })
  }
  return pairs
}

export const formatNumber = new Intl.NumberFormat(undefined, { maximumSignificantDigits: 6 }).format
export const timestamp = (iso: string) => iso.replace('T', ' ').replace('+00:00', '').replace('.000000', '')
