import { useState } from 'react'
import type { Listing } from '../types'
import { EXCLUDED_SHORT, MISSING, ago, coldRent, euro, meters, ppm, sqm } from '../lib'
import { Heart } from './Heart'
import { OpenLink } from './OpenLink'

const OFFER_TAG: Record<string, string> = { cessione_attivita: 'Cessione', affitto_a_ore: 'A ore' }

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
  const pastry = l.profile === 'pasticceria'
  const offer = pastry ? OFFER_TAG[l.offer_type ?? ''] : undefined
  const facts = [
    sqm(l.area_m2),
    pastry && l.offer_type === 'affitto_a_ore' ? (l.hourly_eur != null ? `${euro(l.hourly_eur)}/ora` : null) : euro(coldRent(l)),
    pastry && l.offer_type === 'cessione_attivita' ? (l.ablose_eur != null ? `buonuscita ${euro(l.ablose_eur)}` : 'buonuscita /') : ppm(l.price_per_m2),
  ]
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
            {offer && <span className="tag tag--offer">{offer}</span>}
            {l.source}, {ago(l.first_seen)}
          </span>
          <span className="card__title">{l.kind ?? l.title}</span>
          <span className="card__facts">
            {facts.map((f, i) => <span key={i} className={f ? '' : 'muted'}>{f ?? MISSING}</span>)}
            {!pastry && l.ceiling_height_m != null && <span className="muted">soffitto {meters(l.ceiling_height_m)}</span>}
            {pastry && l.kitchen === true && <span className="muted">con cucina</span>}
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
