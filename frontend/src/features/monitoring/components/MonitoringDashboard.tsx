import { useEffect, useState } from 'react'
import { Activity, Database, MapPin, Radio, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { monitoringService, type Catalog, type Sensor } from '../services/monitoringService'
import MonitoringHistory from './MonitoringHistory'

const totals = [
  ['locations', 'Locations', MapPin], ['devices', 'Devices', Radio],
  ['sensors', 'Sensors', Activity], ['readings', 'Readings', Database],
] as const

const field = 'mt-1.5 h-10 min-w-0 w-full rounded-lg border bg-background px-2 text-sm font-normal'
const label = 'min-w-0 text-xs font-medium'

function sensorLabel(s: Sensor) {
  return [s.sensor_type, s.unit, s.sensor_name, s.device_name, 'ID ' + s.sensor_id].filter(Boolean).join(' · ')
}

function Explorer({ data, revision }: { data: Catalog; revision: number }) {
  const { sensors, locations } = data
  const [chosen, setLocation] = useState<number>()
  const locationId = (locations.find(l => l.location_id === chosen) ??
    locations.find(l => l.latest_reading) ?? locations[0]).location_id
  const local = sensors.filter(s => s.location_id === locationId)
  const [selected, setSelected] = useState<number>()
  const sensor = local.find(s => s.sensor_id === selected) ?? local.find(s => s.reading_count) ?? local[0]
  const [compare, setCompare] = useState(0)
  const other = sensors.find(s => s.sensor_id === compare && s.sensor_id !== sensor?.sensor_id)
  const [range, setRange] = useState('168')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const custom = range === 'custom'
  const invalid = custom && (!start || !end || Date.parse(start+'Z') > Date.parse(end+'Z'))
  const params = new URLSearchParams()
  if (sensor) params.append('sensor_id', String(sensor.sensor_id))
  if (other) params.append('sensor_id', String(other.sensor_id))
  if (custom) {
    params.set('start', start+'Z')
    params.set('end', end+'Z')
  } else params.set('hours', range)

  return <>
    <section aria-label="History filters" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-[1fr_1.35fr_1.35fr_0.75fr]">
      <label className={label}>Location
        <select className={field} value={locationId} onChange={e => {
          setLocation(Number(e.target.value)); setSelected(undefined); setCompare(0)
        }}>
          {locations.map(l => <option key={l.location_id} value={l.location_id}>{l.location_name} · {l.location_id}</option>)}
        </select>
      </label>
      <label className={label}>Sensor
        <select className={field} disabled={!sensor} value={sensor?.sensor_id ?? ''} onChange={e => {
          setSelected(Number(e.target.value)); setCompare(0)
        }}>
          {local.map(s => <option key={s.sensor_id} value={s.sensor_id}>{sensorLabel(s)}</option>)}
        </select>
      </label>
      <label className={label}>Compare with
        <select className={field} disabled={!sensor} value={other?.sensor_id ?? 0} onChange={e => setCompare(Number(e.target.value))}>
          <option value="0">No comparison</option>
          {sensors.filter(s => s.sensor_id !== sensor?.sensor_id).map(s =>
            <option key={s.sensor_id} value={s.sensor_id}>{s.location_name} · {sensorLabel(s)}</option>)}
        </select>
      </label>
      <label className={label}>Time range
        <select className={field} value={range} onChange={e => {
          setRange(e.target.value)
          const newest = Math.max(...[sensor, other].map(s => s?.latest_reading ? Date.parse(s.latest_reading) : -Infinity))
          if (e.target.value === 'custom' && Number.isFinite(newest) && !start) {
            const last = Math.ceil(newest / 1000) * 1000
            setEnd(new Date(last).toISOString().slice(0,19))
            setStart(new Date(last - Number(range) * 3600000).toISOString().slice(0,19))
          }
        }}>
          <option value="1">1 hour</option><option value="24">24 hours</option><option value="168">7 days</option>
          <option value="720">30 days</option><option value="1440">60 days</option><option value="custom">Custom</option>
        </select>
      </label>
      {custom && <>
        <label className={label}>From (UTC)
          <input className={field} type="datetime-local" step="any" value={start} onChange={e => setStart(e.target.value)} />
        </label>
        <label className={label}>To (UTC)
          <input className={field} type="datetime-local" step="any" value={end} onChange={e => setEnd(e.target.value)} />
        </label>
      </>}
    </section>
    {!sensor ? <p role="status">No sensors at this location.</p> :
      invalid ? <p role="alert">Choose both timestamps in chronological order.</p> :
      <MonitoringHistory key={revision + ':' + params.toString()} query={params.toString()}
        sensors={other ? [sensor, other] : [sensor]} />}
  </>
}

export default function MonitoringDashboard() {
  const [data, setData] = useState<Catalog>()
  const [error, setError] = useState('')
  const [revision, refresh] = useState(0)
  useEffect(() => {
    const ctrl = new AbortController()
    monitoringService.catalog(ctrl.signal).then(result => {
      if (!ctrl.signal.aborted) { setError(''); setData(result) }
    }).catch(err => { if (!ctrl.signal.aborted) setError(err.message) })
    return () => ctrl.abort()
  }, [revision])

  return <div className="mx-auto flex max-w-[1550px] flex-col gap-5 px-4 py-6 md:px-8">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 className="m-0 font-serif text-4xl tracking-tight">Environmental monitoring</h1>
        <p className="mt-1 text-sm text-muted-foreground">Company inventory and recorded measurements · UTC</p>
      </div>
      <Button variant="outline" onClick={() => refresh(r => r + 1)}><RefreshCw />Refresh</Button>
    </header>
    {error ? <p role="alert">{error}</p> : !data ? <Skeleton aria-label="Loading inventory" className="h-48" /> :
      <>
        <dl aria-label="Company totals" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {totals.map(([key, title, Icon]) => <div key={key} className="rounded-xl border px-4 py-3">
            <dt className="flex items-center gap-2 text-sm text-muted-foreground"><Icon size={16} />{title}</dt>
            <dd className="mt-1 text-2xl font-semibold tabular-nums">{data.summary[key].toLocaleString()}</dd>
          </div>)}
        </dl>
        {data.locations.length ? <Explorer data={data} revision={revision} /> :
          <p role="status">No locations for this company. Add inventory or import a dataset to begin.</p>}
      </>}
  </div>
}
