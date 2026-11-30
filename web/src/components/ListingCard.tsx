import type { Listing, Mark } from '../types'
import { MARK_LABEL, euro, meters, ppm, sqm } from '../lib'
import { ScorePole } from './Gauges'

interface Props {
  listing: Listing
  selected: boolean
  isNew: boolean
  mark: Mark | undefined
  onSelect: (id: string) => void
}

export function ListingCard({ listing: l, selected, isNew, mark, onSelect }: Props) {
  return (
    <li>
      <button
        className={`card${selected ? ' is-selected' : ''}${mark === 'discarded' ? ' is-discarded' : ''}${!l.active ? ' is-gone' : ''}`}
        onClick={() => onSelect(l.id)}
        aria-current={selected || undefined}
      >
        <ScorePole score={l.score} verdict={l.verdict} />
        <span className="card__body">
          <span className="card__where">
            {l.district ?? 'Berlino'} {l.postal_code}
            {isNew && <span className="tag tag--new">Nuovo</span>}
            {mark && mark !== 'discarded' && <span className={`tag tag--${mark}`}>{MARK_LABEL[mark]}</span>}
            {!l.active && <span className="tag">Forse scaduto</span>}
          </span>
          <span className="card__title">{l.title}</span>
          <span className="card__facts">
            {l.area_m2 != null && <span>{sqm(l.area_m2)}</span>}
            {l.rent_eur != null && <span>{euro(l.rent_eur)}</span>}
            {l.price_per_m2 != null && <span className="muted">{ppm(l.price_per_m2)}</span>}
            {l.ceiling_height_m != null && <span className="muted">soffitto {meters(l.ceiling_height_m)}</span>}
            {l.area_m2 == null && l.rent_eur == null && <span className="muted">Metratura e prezzo su richiesta</span>}
          </span>
        </span>
      </button>
    </li>
  )
}
