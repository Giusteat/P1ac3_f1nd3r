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
export const isNew = (l: Listing, p: Personal) => !p.seen[`${l.profile}/${l.id}`]

const KEY = 'place-finder:personal:v2'
const empty: Personal = { favorites: {}, notes: {}, seen: {} }

/** Chiave personale di un annuncio dentro un progetto: preferiti, note e "visto" sono separati per progetto. */
export const pkey = (l: { profile: string; id: string }) => `${l.profile}/${l.id}`

function migrate(rec: Record<string, any>) {
  // preferiti salvati prima dei progetti multipli: erano tutti della palestra
  return Object.fromEntries(Object.entries(rec).map(([k, v]) => [k.includes('/') ? k : `pole/${k}`, v]))
}

function load(): Personal {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return empty
    const p = { ...empty, ...JSON.parse(raw) }
    return { favorites: migrate(p.favorites), notes: migrate(p.notes), seen: migrate(p.seen) }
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

/** Indirizzi: #/pole, #/pasticceria, #/pasticceria/l/<id>. Il vecchio #/l/<id> apre nella palestra. */
export function useRoute(defaultProfile: string): [string, string | null, (profile: string, id: string | null) => void] {
  const read = (): [string, string | null] => {
    const h = location.hash
    let m = h.match(/^#\/l\/(.+)$/)
    if (m) return ['pole', decodeURIComponent(m[1])]
    m = h.match(/^#\/([\w-]+)(?:\/l\/(.+))?$/)
    if (m) return [m[1], m[2] ? decodeURIComponent(m[2]) : null]
    return [defaultProfile, null]
  }
  const [route, setRoute] = useState<[string, string | null]>(read)
  useEffect(() => {
    const on = () => setRoute(read())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  const go = useCallback((profile: string, id: string | null) => {
    location.hash = id ? `#/${profile}/l/${encodeURIComponent(id)}` : `#/${profile}`
    setRoute([profile, id])
  }, [])
  return [route[0], route[1], go]
}
