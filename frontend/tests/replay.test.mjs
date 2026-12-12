import { test } from 'node:test'
import assert from 'node:assert/strict'
import { paired, prepare, snapshot, trace } from '../src/features/monitoring/replay.ts'

const sensors = [{sensor_id: 1}, {sensor_id: 2}]
const reading = (sensor_id, recorded_at, value, unit = null) => ({sensor_id, recorded_at, value, unit})
const t1 = '2026-11-01T00:00:00.000001+00:00'
const t2 = '2026-11-01T00:00:00.000002+00:00'
const t3 = '2026-11-01T08:09:00.000000+00:00'

test('one event clock, separate measurement units and no future values', () => {
  const {times, series} = prepare([
    reading(1, t1, -2), reading(1, t2, 4), reading(2, t2, 0),
    reading(1, t3, 21, 'mV'), reading(2, t3, 7),
  ], sensors)
  assert.deepEqual(times, [t1, t2, t3])
  assert.equal(series.length, 3)
  assert.equal(snapshot(series[1].rows, t1).latest, undefined)
  assert.equal(snapshot(series[1].rows, t2).latest.value, 0)
  assert.equal(snapshot(series[0].rows, t2).average, 1)
  assert.deepEqual(paired(series[0].rows, series[1].rows), [{time:t2, x:4, y:0}])
})

test('ambiguous matches do not produce scatter points', () => {
  assert.deepEqual(paired([reading(1,t1,1), reading(1,t1,2)], [reading(2,t1,3)]), [])
})

test('dense charts keep actual extrema and endpoints in order', () => {
  const rows = Array.from({length:20000}, (_,i) => ({value: i === 15 ? 99999 : i, i}))
  const points = trace(rows)
  assert.ok(points.length <= 800)
  assert.ok(points.includes(rows[15]))
  assert.equal(points.at(-1), rows.at(-1))
  assert.ok(points.every((p,i) => !i || points[i-1].i < p.i))
})
