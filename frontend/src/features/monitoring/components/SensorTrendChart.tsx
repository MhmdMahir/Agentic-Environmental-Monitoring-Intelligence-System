import { useId } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip, XAxis, YAxis,
} from 'recharts'
import { formatNumber, paired, snapshot, timestamp, trace } from '../replay'
import type { Sensor } from '../services/monitoringService'

type Panel = ReturnType<typeof snapshot> & { sensor: Sensor }
const colors = ['#3169db', '#0c9986']
const tick = { fill: 'var(--muted-foreground)', fontSize: 11 }
const tooltip = { backgroundColor: 'var(--background)', borderColor: 'var(--border)', borderRadius: 10, fontSize: 13 }
const panelClass = 'min-w-0 rounded-xl border p-4 md:p-5'
const axisTime = (ms: number) => new Date(ms).toISOString().slice(5, 16).replace('T', ' ')

export default function SensorTrendChart({ panel, times, at, ordinal }: {
  panel: Panel; times: string[]; at: string; ordinal: number
}) {
  const id = useId()
  const { sensor, latest, visible, min, max, average } = panel
  const color = colors[ordinal % colors.length]
  const start = Date.parse(times[0])
  const end = Date.parse(times[times.length - 1])
  const points = trace(visible).map(row => ({ ...row, ms: Date.parse(row.recorded_at) }))
  const days = new Map<string, number>()
  for (const row of visible) {
    const day = row.recorded_at.slice(0,10)
    days.set(day, (days.get(day) ?? 0) + 1)
  }
  return <section className={panelClass} aria-label={'History for ' + sensor.sensor_name}>
    <h2 className="flex items-center gap-2 break-all text-lg font-semibold">
      <span className="size-2.5 shrink-0 rounded-full" style={{ backgroundColor: color }} />
      {sensor.sensor_type} {latest?.unit && ' · ' + latest.unit}
    </h2>
    <p className="mt-1 break-words text-xs text-muted-foreground">
      {sensor.location_name} / {sensor.device_name} / {sensor.sensor_name} · ID {sensor.sensor_id}
    </p>
    {!latest ? <p className="mt-6 text-sm">No reading yet at this timestamp.</p> : <>
      <dl className="my-5 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        {([['Latest', latest.value], ['Average', average], ['Minimum', min], ['Maximum', max]] as const).map(([name, value]) =>
          <div key={name}><dt className="text-xs text-muted-foreground">{name}</dt>
            <dd className="mt-1 break-words text-xl font-semibold tabular-nums">{formatNumber(value)}</dd></div>)}
      </dl>
      {visible.length > 1 && end > start &&
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={points} margin={{ top: 10, right: 12 }}>
              <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.24} />
                <stop offset="100%" stopColor={color} stopOpacity={0.01} />
              </linearGradient></defs>
              <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 4" />
              <XAxis type="number" dataKey="ms" domain={[start, end]} tick={tick} minTickGap={24}
                tickFormatter={n => end - start < 60000 ? new Date(n).toISOString().slice(11,23) : axisTime(n)} />
              <YAxis width={54} domain={['auto', 'auto']} tick={tick} />
              <Tooltip contentStyle={tooltip} labelFormatter={(_, payload) => {
                const time = payload[0]?.payload?.recorded_at
                return time ? timestamp(time) + ' UTC' : ''
              }} />
              <ReferenceLine y={average} stroke="var(--muted-foreground)" strokeDasharray="4 4" />
              <ReferenceLine x={Date.parse(at)} stroke={color} />
              <Area type="linear" dataKey="value" name={sensor.sensor_type} strokeWidth={2} stroke={color}
                fill={'url(#' + id + ')'} dot={points.length < 35} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>}
      <p className="text-xs leading-relaxed text-muted-foreground">
        {visible.length.toLocaleString()} observations · {latest.unit || 'Unit unspecified'} · {latest.timeframe || 'Interval unspecified'}
        {visible.length > 1 && end > start && ' · Dashed line shows mean'}
        {points.length < visible.length && ' · Chart shows sampled extrema'}
        <br />Last observation {timestamp(latest.recorded_at)} UTC {latest.quality_status && ' · ' + latest.quality_status}
      </p>
      {days.size > 1 && <div className="mt-4 border-t pt-4">
        <h3 className="text-sm font-medium">Observations by day · UTC</h3>
        <div className="mt-2 h-28">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={Array.from(days, ([day, count]) => ({ day, count }))}>
              <XAxis dataKey="day" tick={tick} tickFormatter={d => d.slice(5)} minTickGap={16} />
              <YAxis width={40} tick={tick} allowDecimals={false} />
              <Tooltip contentStyle={tooltip} />
              <Bar dataKey="count" fill={color} radius={[4,4,0,0]} maxBarSize={40} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>}
    </>}
  </section>
}

export function Comparison({ a, b }: { a: Panel; b: Panel }) {
  if (!a.latest || !b.latest || a.sensor.sensor_id === b.sensor.sensor_id) return null
  const pairs = paired(a.visible, b.visible)
  if (pairs.length < 2) return <p role="status" className="text-sm">A comparison plot needs two shared timestamps with one reading per sensor.</p>
  const name = (panel: Panel) => [panel.sensor.sensor_type, panel.latest?.unit, 'ID ' + panel.sensor.sensor_id].filter(Boolean).join(' · ')
  return <section className={panelClass} aria-label="Paired readings">
    <h2 className="font-semibold">Paired readings</h2>
    <p className="mb-3 text-sm text-muted-foreground">{pairs.length} shared timestamps · X {name(a)} · Y {name(b)}</p>
    <div className="h-56">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ right: 20, top: 10 }}>
          <CartesianGrid stroke="var(--border)" strokeDasharray="3 4" />
          <XAxis dataKey="x" type="number" name={name(a)} domain={['auto','auto']} tick={tick} />
          <YAxis dataKey="y" type="number" name={name(b)} domain={['auto','auto']} tick={tick} />
          <Tooltip contentStyle={tooltip} />
          <Scatter data={pairs} fill={colors[1]} fillOpacity={0.6} isAnimationActive={false} />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  </section>
}
