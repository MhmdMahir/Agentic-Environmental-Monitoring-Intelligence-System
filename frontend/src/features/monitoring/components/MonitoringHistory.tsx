import { useEffect, useMemo, useState } from 'react'
import { Pause, Play, SkipBack, SkipForward } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { monitoringService, type History, type Sensor } from '../services/monitoringService'
import { prepare, snapshot, timestamp } from '../replay'
import SensorTrendChart, { Comparison } from './SensorTrendChart'

function Replay({ history, sensors }: { history: History; sensors: Sensor[] }) {
  const { times, series } = useMemo(() => prepare(history.readings, sensors), [history, sensors])
  const last = times.length - 1
  const [index, seek] = useState(last)
  const [playing, play] = useState(false)
  const [speed, setSpeed] = useState(1)
  const at = times[index]
  useEffect(() => {
    if (!playing) return
    const timer = window.setTimeout(() => {
      seek(index + 1)
      if (index + 1 === last) play(false)
    }, 1000 / speed)
    return () => window.clearTimeout(timer)
  }, [index, last, playing, speed])

  function jump(i: number) {
    play(false)
    seek(i)
  }

  if (!times.length) return <p role="status">No readings in this window. Try a different sensor or range.</p>
  const panels = series.map(group => ({ ...group, ...snapshot(group.rows, at) }))
  return <>
    <section aria-label="Historical playback" className="rounded-xl border bg-secondary p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button size="icon" variant="outline" aria-label="Previous timestamp" disabled={!index} onClick={() => jump(index - 1)}><SkipBack /></Button>
          <Button disabled={!last} className="w-24" onClick={() => {
            if (index === last) seek(0)
            play(!playing)
          }}>
            {playing ? <Pause /> : <Play />}{playing ? 'Pause' : index === last ? 'Replay' : index ? 'Resume' : 'Play'}
          </Button>
          <Button size="icon" variant="outline" aria-label="Next timestamp" disabled={index === last} onClick={() => jump(index + 1)}><SkipForward /></Button>
          <select aria-label="Playback speed" className="h-9 rounded-lg border bg-background px-2 text-sm" value={speed}
            onChange={e => setSpeed(Number(e.target.value))}>
            {[0.5, 1, 2, 4, 8].map(n => <option key={n} value={n}>{n}×</option>)}
          </select>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs tabular-nums">
          <span>{index + 1} / {times.length}</span>
          <input aria-label="Jump to UTC timestamp" className="min-w-0 max-w-full rounded-lg border bg-background p-2" type="datetime-local" step="any"
            value={at.slice(0, 23)} onChange={e => {
              if (!e.target.value) return
              const target = Date.parse(e.target.value + 'Z')
              const next = times.findIndex(t => Date.parse(t) >= target)
              jump(next === -1 ? last : next)
            }} />
        </div>
      </div>
      <input className="mt-4 block w-full cursor-pointer accent-blue-600" type="range" min={0} max={last} value={index}
        aria-label="Recorded timeline" aria-valuetext={timestamp(at) + ' UTC'} disabled={!last}
        onChange={e => jump(Number(e.target.value))} />
      <div className="mt-2 flex flex-wrap justify-between gap-1 text-xs text-muted-foreground">
        <span>Through <time className="font-medium text-foreground" dateTime={at}>{timestamp(at)} UTC</time></span>
        <span>1× = one recorded timestamp per second</span>
      </div>
    </section>
    {sensors.filter(s => !series.some(g => g.sensor === s)).map(s =>
      <p role="status" key={s.sensor_id}>No readings for {s.sensor_name} in this window.</p>)}
    <div className={'grid gap-4 ' + (panels.length > 1 ? 'xl:grid-cols-2' : '')}>
      {panels.map((p, i) => <SensorTrendChart key={p.key} panel={p} times={times} at={at} ordinal={i} />)}
    </div>
    {panels.length === 2 && <Comparison a={panels[0]} b={panels[1]} />}
  </>
}

export default function MonitoringHistory({ query, sensors }: { query: string; sensors: Sensor[] }) {
  const [history, setHistory] = useState<History>()
  const [error, setError] = useState('')
  useEffect(() => {
    const ctrl = new AbortController()
    monitoringService.history(query, ctrl.signal).then(result => {
      if (!ctrl.signal.aborted) setHistory(result)
    }).catch(err => { if (!ctrl.signal.aborted) setError(err.message) })
    return () => ctrl.abort()
  }, [query])
  if (error) return <p role="alert">{error}</p>
  if (!history) return <Skeleton aria-label="Loading history" className="h-80" />
  return <Replay history={history} sensors={sensors} />
}
