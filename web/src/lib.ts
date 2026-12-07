import { useCallback, useEffect, useState } from 'react'
import type { Listing, Personal } from './types'

const nf = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 0 })
const nf1 = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1 })
const nf2 = new Intl.NumberFormat('it-IT', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const df = new Intl.DateTimeFormat('it-IT', { day: 'numeric', month: 'short', year: 'numeric' })

export const MISSING = '/'
export const euro = (n: number | null) => (n == null ? null : `${nf.format(n)} €`)
export const sqm = (n: number | null) => (n == null ? null : `${nf.format(n)} m²`)
export const ppm = (n: number | null) => (n == null ? null : `${nf1.format(n)} €/m²`)
export const meters = (n: number | null) => (n == null ? null : `${nf2.format(n)} m`)
export const date = (iso: string | null) => (iso ? df.format(new Date(iso)) : null)

export function ago(iso: string | null | undefined): string {
  if (!iso) return ''
  const diff = (Date.now() - new Date(iso).getTime()) / 1000
  if (diff < 90) return 'adesso'
  if (diff < 3600) return `${Math.round(diff / 60)} min fa`
  if (diff < 86400) return `${Math.round(diff / 3600)} ore fa`
  const d = Math.round(diff / 86400)
  return d === 1 ? 'ieri' : `${d} giorni fa`
}

/** Esclusi solo per motivi chiari (vendita, "cerco", coworking, affitto a ore): il motivo è scritto. */
export const isExcluded = (l: Listing) => !!l.excluded_reason

export const EXCLUDED_SHORT: Record<string, string> = {
  vendita: 'Vendita',
  cerco: 'Cerco',
  postazione_coworking: 'Coworking',
  affitto_a_ore: 'A ore',
}

export const SPORT_LABEL: Record<string, string> = {
  possibile: 'Possibile',
  escluso: 'Escluso',
  non_detto: '/',
}

/** Affitto freddo, con il vecchio campo unico come riserva. */
export const coldRent = (l: Listing) => l.rent_cold_eur ?? (l.rent_type === 'warm' ? null : l.rent_eur)

/** Affitto per filtri e ordinamento: il caldo se c'è, altrimenti il freddo. */
export const rentForBudget = (l: Listing) => l.rent_warm_eur ?? coldRent(l)

/** Limite del profilo: gli affitti più alti non si mostrano (restano nei dati per l'archivio prezzi). */
export const withinBudget = (l: Listing, max: number | null | undefined) => {
  const r = rentForBudget(l)
  return max == null || r == null || r <= max
}

/** "Nuovo" = non ancora aperto da te. */
export const isNew = (l: Listing, p: Personal) => !p.seen[l.id]

const KEY = 'place-finder:personal:v2'
const empty: Personal = { favorites: {}, notes: {}, seen: {} }

function load(): Personal {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? { ...empty, ...JSON.parse(raw) } : empty
  } catch {
    return empty
  }
}

export function usePersonal() {
  const [personal, setPersonal] = useState<Personal>(load)
  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(personal))
    } catch {
      /* storage pieno o disattivato: si lavora in memoria */
    }
  }, [personal])

  const toggleFavorite = useCallback((id: string) => {
    setPersonal((p) => {
      const favorites = { ...p.favorites }
      if (favorites[id]) delete favorites[id]
      else favorites[id] = true
      return { ...p, favorites }
    })
  }, [])
  const setNote = useCallback((id: string, note: string) => {
    setPersonal((p) => ({ ...p, notes: { ...p.notes, [id]: note } }))
  }, [])
  const markSeen = useCallback((id: string) => {
    setPersonal((p) => (p.seen[id] ? p : { ...p, seen: { ...p.seen, [id]: true } }))
  }, [])
  return { personal, toggleFavorite, setNote, markSeen }
}

/** Rotta minima: #/l/<id> apre un annuncio (link dalle notifiche Telegram). */
export function useHashSelection(): [string | null, (id: string | null) => void] {
  const read = () => {
    const m = location.hash.match(/^#\/l\/(.+)$/)
    return m ? decodeURIComponent(m[1]) : null
  }
  const [id, setId] = useState<string | null>(read)
  useEffect(() => {
    const on = () => setId(read())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const select = useCallback((next: string | null) => {
    if (next) location.hash = `#/l/${encodeURIComponent(next)}`
    else history.pushState('', document.title, location.pathname + location.search)
    setId(next)
  }, [])
  return [id, select]
}
