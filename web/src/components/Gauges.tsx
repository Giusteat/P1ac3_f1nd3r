import type { Verdict } from '../types'
import { meters } from '../lib'

/** Il punteggio come un palo che si riempie dal basso: il segno distintivo dell'app. */
export function ScorePole({ score, verdict, size = 'sm' }: { score: number | null; verdict: Verdict | null; size?: 'sm' | 'lg' }) {
  const s = Math.max(0, Math.min(100, score ?? 0))
  return (
    <div className={`pole pole--${size} v-${verdict ?? 'no'}`} role="img" aria-label={`Punteggio ${s} su 100`}>
      <span className="pole__num">{score ?? '–'}</span>
      <span className="pole__track">
        <span className="pole__fill" style={{ height: `${s}%` }} />
      </span>
    </div>
  )
}

const SCALE_MIN = 2 // la scala parte da 2 m: sotto non serve leggere
const SCALE_MAX = 4.6
const MIN_OK = 2.8
const IDEAL = 3.2

/** Altezza del soffitto contro il minimo per i pali. */
export function CeilingGauge({ height }: { height: number | null }) {
  const known = height != null
  const h = Math.max(SCALE_MIN, Math.min(height ?? 0, SCALE_MAX))
  const pct = (v: number) => `${((v - SCALE_MIN) / (SCALE_MAX - SCALE_MIN)) * 100}%`
  const status = !known ? 'unknown' : height! >= IDEAL ? 'good' : height! >= MIN_OK ? 'ok' : 'low'
  const text = {
    unknown: "Non indicata nell'annuncio: chiedila prima di tutto.",
    good: 'Alta abbastanza per pali da 3 m e figure in alto.',
    ok: 'Ci stanno i pali, ma le figure in alto saranno strette.',
    low: 'Troppo bassa per un palo standard.',
  }[status]
  return (
    <div className={`ceiling ceiling--${status}`}>
      <div className="ceiling__scale" aria-hidden>
        <span className="ceiling__fill" style={{ height: known ? pct(h) : '100%' }} />
        <span className="ceiling__mark" style={{ bottom: pct(MIN_OK) }}>
          <i>2,80</i>
        </span>
        <span className="ceiling__mark ceiling__mark--ideal" style={{ bottom: pct(IDEAL) }}>
          <i>3,20</i>
        </span>
      </div>
      <div className="ceiling__text">
        <strong>{known ? meters(height) : '?'}</strong>
        <span>Altezza soffitto</span>
        <p>{text}</p>
      </div>
    </div>
  )
}
