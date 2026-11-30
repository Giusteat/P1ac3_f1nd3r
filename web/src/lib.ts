import { useCallback, useEffect, useState } from 'react'
import type { Listing, Mark, Personal, Verdict } from './types'

const nf = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 0 })
const nf1 = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1 })
const nf2 = new Intl.NumberFormat('it-IT', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export const euro = (n: number | null) => (n == null ? '–' : `${nf.format(n)} €`)
export const sqm = (n: number | null) => (n == null ? '–' : `${nf.format(n)} m²`)
export const ppm = (n: number | null) => (n == null ? '–' : `${nf1.format(n)} €/m²`)
export const meters = (n: number | null) => (n == null ? '–' : `${nf2.format(n)} m`)

export function ago(iso: string | null | undefined): string {
  if (!iso) return ''
  const diff = (Date.now() - new Date(iso).getTime()) / 1000
  if (diff < 90) return 'adesso'
  if (diff < 3600) return `${Math.round(diff / 60)} min fa`
  if (diff < 86400) return `${Math.round(diff / 3600)} ore fa`
  const d = Math.round(diff / 86400)
  return d === 1 ? 'ieri' : `${d} giorni fa`
}

export const VERDICT_LABEL: Record<Verdict, string> = {
  top: 'Da vedere subito',
  buono: 'Promettente',
  forse: 'Forse',
  no: 'Non adatto',
}

export const MARK_LABEL: Record<Mark, string> = {
  saved: 'Salvato',
  contacted: 'Contattato',
  visit: 'Visita fissata',
  discarded: 'Scartato',
}

export function isNew(l: Listing, personal: Personal): boolean {
  if (personal.seen[l.id]) return false
  if (!l.first_seen) return false
  return Date.now() - new Date(l.first_seen).getTime() < 3 * 86400 * 1000
}

/** Stato personale salvato nel browser (preferiti, note, già visti). */
const KEY = 'place-finder:personal:v1'
const empty: Personal = { marks: {}, notes: {}, seen: {} }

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

  const setMark = useCallback((id: string, mark: Mark | null) => {
    setPersonal((p) => {
      const marks = { ...p.marks }
      if (mark) marks[id] = mark
      else delete marks[id]
      return { ...p, marks }
    })
  }, [])
  const setNote = useCallback((id: string, note: string) => {
    setPersonal((p) => ({ ...p, notes: { ...p.notes, [id]: note } }))
  }, [])
  const markSeen = useCallback((id: string) => {
    setPersonal((p) => (p.seen[id] ? p : { ...p, seen: { ...p.seen, [id]: true } }))
  }, [])
  const replaceAll = useCallback((next: Personal) => setPersonal({ ...empty, ...next }), [])
  return { personal, setMark, setNote, markSeen, replaceAll }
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
