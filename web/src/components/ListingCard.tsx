import { useState } from 'react'
import type { Listing } from '../types'
import { EXCLUDED_SHORT, MISSING, ago, coldRent, euro, meters, ppm, sqm } from '../lib'
import { Heart } from './Heart'
import { OpenLink } from './OpenLink'

interface Props {
  listing: Listing
  selected: boolean
  isNew: boolean
  favorite: boolean
  alsoFor: string[]
  onSelect: (id: string) => void
  onFavorite: () => void
}

export function ListingCard({ listing: l, selected, isNew, favorite, alsoFor, onSelect, onFavorite }: Props) {
  const [imgOk, setImgOk] = useState(true)
  const facts = [sqm(l.area_m2), euro(coldRent(l)), ppm(l.price_per_m2)]
  return (
    <li className={`card${selected ? ' is-selected' : ''}${!l.active ? ' is-closed' : ''}`}>
      <button className="card__open" onClick={() => onSelect(l.id)} aria-current={selected || undefined}>
        <span className="card__thumb">
          {l.image && imgOk ? (
            <img src={l.image} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
          ) : (
            <span className="card__nothumb" aria-hidden />
          )}
        </span>
        <span className="card__body">
          <span className="card__src">
            {isNew && !l.excluded_reason && <span className="tag tag--new">Nuovo</span>}
            {!l.active && <span className="tag tag--closed">Chiuso</span>}
            {l.excluded_reason && (
              <span className="tag tag--excluded" title={l.excluded_reason}>{EXCLUDED_SHORT[l.offer_type ?? ''] ?? 'Escluso'}</span>
            )}
            {l.source}, {ago(l.first_seen)}
          </span>
          <span className="card__title">{l.kind ?? l.title}</span>
          <span className="card__facts">
            {facts.map((f, i) => <span key={i} className={f ? '' : 'muted'}>{f ?? MISSING}</span>)}
            {l.ceiling_height_m != null && <span className="muted">soffitto {meters(l.ceiling_height_m)}</span>}
          </span>
          <span className="card__where">
            {l.district ?? 'Berlino'} {l.postal_code}
            {alsoFor.length > 0 && <span className="tag tag--also">Anche per: {alsoFor.join(', ')}</span>}
          </span>
        </span>
      </button>
      <span className="card__actions">
        <Heart on={favorite} onToggle={onFavorite} />
        <OpenLink url={l.url} source={l.source} />
      </span>
    </li>
  )
}
