import type { Range } from '../types'

interface Props {
  label: string
  value: Range
  min: number
  max: number
  step: number
  format: (n: number) => string
  /** se vero, il massimo vuol dire "e oltre" */
  openEnd?: boolean
  onChange: (r: Range) => void
}

/** Barra con due cursori: da … a … Agli estremi il filtro è spento. */
export function RangeSlider({ label, value, min, max, step, format, openEnd, onChange }: Props) {
  const a = value[0] ?? min
  const b = value[1] ?? max
  const set = (na: number, nb: number) => onChange([na <= min ? null : na, nb >= max ? null : nb])
  const pa = ((a - min) / (max - min)) * 100
  const pb = ((b - min) / (max - min)) * 100
  const text =
    value[0] == null && value[1] == null ? 'Qualsiasi'
    : `${value[0] == null ? format(min) : format(a)} – ${value[1] == null ? format(max) + (openEnd ? '+' : '') : format(b)}`
  return (
    <div className="range">
      <div className="range__head">
        <span>{label}</span>
        <span className={`range__val${value[0] != null || value[1] != null ? ' is-on' : ''}`}>{text}</span>
      </div>
      <div className="range__track" style={{ ['--a' as string]: `${pa}%`, ['--b' as string]: `${pb}%` }}>
        <input
          type="range" min={min} max={max} step={step} value={a} aria-label={`${label}, da`}
          onChange={(e) => set(Math.min(Number(e.target.value), b - step), b)}
        />
        <input
          type="range" min={min} max={max} step={step} value={b} aria-label={`${label}, a`}
          onChange={(e) => set(a, Math.max(Number(e.target.value), a + step))}
        />
      </div>
    </div>
  )
}
