import { useState } from 'react'
import type { Item } from '../types'
import { EXCLUDED_SHORT, MISSING, ago, coldRent, euro, meters, ppm, sqm } from '../lib'
import { Heart } from './Heart'
import { OpenLink } from './OpenLink'
import { ProjectDots } from './ProjectDots'

const OFFER_TAG: Record<string, string> = { cessione_attivita: 'Cessione', affitto_a_ore: 'A ore' }

interface Props {
  item: Item
  project: string
  selected: boolean
  isNew: boolean
  favorite: boolean
  onSelect: (id: string) => void
  onFavorite: () => void
}

export function ListingCard({ item, project, selected, isNew, favorite, onSelect, onFavorite }: Props) {
  const [imgOk, setImgOk] = useState(true)
  const l = item.l
  const pastry = item.by.pasticceria
  const pole = item.by.pole
  const showPastry = !!pastry && project !== 'pole'
  const showPole = !!pole && project !== 'pasticceria'
  const offer = showPastry ? OFFER_TAG[pastry.offer_type ?? ''] : undefined
  const hourly = showPastry && pastry.offer_type === 'affitto_a_ore'
  const facts = [
    sqm(l.area_m2),
    hourly ? (pastry.hourly_eur != null ? `${euro(pastry.hourly_eur)}/ora` : null) : euro(coldRent(l)),
    showPastry && pastry.offer_type === 'cessione_attivita'
      ? (pastry.ablose_eur != null ? `buonuscita ${euro(pastry.ablose_eur)}` : 'buonuscita /')
      : ppm(l.price_per_m2),
  ]
  const excl = item.excluded ? Object.values(item.by).find((x) => x.excluded_reason) : undefined
  const dots = project === 'all' ? item.allProjects : [project]
  return (
    <li className={`card${selected ? ' is-selected' : ''}${!item.active ? ' is-closed' : ''}`}>
      <span className="card__rail"><ProjectDots projects={item.excluded ? dots : dots.filter((p) => item.projects.includes(p))} /></span>
      <button className="card__open" onClick={() => onSelect(item.id)} aria-current={selected || undefined}>
        <span className="card__thumb">
          {l.image && imgOk ? (
            <img src={l.image} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
          ) : (
            <span className="card__nothumb" aria-hidden />
          )}
        </span>
        <span className="card__body">
          <span className="card__src">
            {isNew && !item.excluded && <span className="tag tag--new">Nuovo</span>}
            {!item.active && <span className="tag tag--closed">Chiuso</span>}
            {excl && <span className="tag tag--excluded" title={excl.excluded_reason ?? ''}>{EXCLUDED_SHORT[excl.offer_type ?? ''] ?? 'Escluso'}</span>}
            {offer && <span className="tag tag--offer">{offer}</span>}
            {l.source}, {ago(l.first_seen)}
          </span>
          <span className="card__title">{l.kind ?? l.title}</span>
          <span className="card__facts">
            {facts.map((f, i) => <span key={i} className={f ? '' : 'muted'}>{f ?? MISSING}</span>)}
            {showPole && pole.ceiling_height_m != null && <span className="muted">soffitto {meters(pole.ceiling_height_m)}</span>}
            {showPastry && pastry.kitchen === true && <span className="muted">con cucina</span>}
          </span>
          <span className="card__where">{l.district ?? 'Berlino'} {l.postal_code}</span>
        </span>
      </button>
      <span className="card__actions">
        <Heart on={favorite} onToggle={onFavorite} />
        <OpenLink url={l.url} source={l.source} />
      </span>
    </li>
  )
}
