import type { Filters, Item, Listing, Range } from './types'
import { coldRent, rentForBudget } from './lib'

export const RENT_MAX = 4000
export const AREA_MAX = 300
export const PPM_MAX = 50
export const CEIL_MAX = 6
export const ABLOSE_MAX = 150000

export const DEFAULT_FILTERS: Filters = {
  view: 'all', districts: [], postcodes: [], rent: [null, null], area: [null, null], sort: 'recent',
  ppm: [null, null], floor: 'all', availBy: '', noCommission: false, sources: [], photoOnly: false,
  ceiling: [null, null], sport: 'all',
  offer: 'all', ablose: [null, null], kitchen: false, gastro: false, exhaust: false, grease: false,
  threePhase: false, shopfront: false, outdoor: false,
}

/** Un valore mancante non viene mai nascosto da un filtro da–a: "non possiamo perdere cose". */
const inRange = (v: number | null | undefined, [a, b]: Range) => v == null || ((a == null || v >= a) && (b == null || v <= b))
const rangeOn = ([a, b]: Range) => a != null || b != null

export function floorClass(f: string | null): 'terra' | 'sotto' | 'alto' | null {
  if (!f) return null
  const s = f.toLowerCase()
  if (/souterrain|seminterrat|keller|untergeschoss|\bug\b|-1/.test(s)) return 'sotto'
  if (/terra|\beg\b|erdgeschoss|hochparterre|parterre|^0$/.test(s)) return 'terra'
  if (/\d|og|piano|obergeschoss|dach/.test(s)) return 'alto'
  return null
}

function availDate(s: string | null): string | null {
  if (!s) return null
  const t = s.toLowerCase()
  if (/sofort|subito|frei|immediat|ab jetzt/.test(t)) return new Date().toISOString().slice(0, 10)
  const m = t.match(/(\d{1,2})\.(\d{1,2})\.(\d{2,4})/)
  if (m) return `${m[3].length === 2 ? '20' + m[3] : m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`
  const y = t.match(/(\d{4})-(\d{2})-(\d{2})/)
  return y ? y[0] : null
}

export const OFFER_OF = (l: Listing) =>
  l.offer_type === 'cessione_attivita' ? 'cessione' : l.offer_type === 'affitto_a_ore' ? 'ore' : 'affitto'

function passCommon(i: Item, f: Filters) {
  const l = i.l
  if (f.districts.length && !f.districts.includes(l.district ?? '')) return false
  if (f.postcodes.length && !f.postcodes.includes(l.postal_code ?? '')) return false
  if (!inRange(rentForBudget(l), f.rent)) return false
  if (!inRange(l.area_m2, f.area)) return false
  if (!inRange(l.price_per_m2, f.ppm)) return false
  if (f.floor !== 'all') {
    const c = floorClass(l.floor)
    if (c != null && c !== f.floor) return false
  }
  if (f.availBy) {
    const d = availDate(l.available_from)
    if (d != null && d > f.availBy) return false
  }
  if (f.noCommission && l.commission === true) return false
  if (f.sources.length && ![l.source, ...(l.also_on ?? []).map((x) => x.source)].some((s) => f.sources.includes(s))) return false
  if (f.photoOnly && !l.image) return false
  return true
}

export const poleActive = (f: Filters) => rangeOn(f.ceiling) || f.sport !== 'all'
export const pastryActive = (f: Filters) =>
  f.offer !== 'all' || rangeOn(f.ablose) || f.kitchen || f.gastro || f.exhaust || f.grease || f.threePhase || f.shopfront || f.outdoor

function passPole(l: Listing, f: Filters) {
  if (!inRange(l.ceiling_height_m, f.ceiling)) return false
  if (f.sport === 'yes' && l.sport_use !== 'possibile') return false
  if (f.sport === 'not_excluded' && l.sport_use === 'escluso') return false
  return true
}

function passPastry(l: Listing, f: Filters) {
  if (f.offer !== 'all' && OFFER_OF(l) !== f.offer) return false
  if (rangeOn(f.ablose) && !inRange(l.ablose_eur, f.ablose)) return false
  // le caselle sì/no chiedono che la cosa ci sia davvero
  if (f.kitchen && l.kitchen !== true) return false
  if (f.gastro && l.gastro_license !== true) return false
  if (f.exhaust && l.exhaust !== true) return false
  if (f.grease && l.grease_trap !== true) return false
  if (f.threePhase && l.three_phase !== true) return false
  if (f.shopfront && l.shopfront !== true) return false
  if (f.outdoor && l.outdoor !== true) return false
  return true
}

/** In "Tutto" un filtro di un progetto vale solo per quel progetto: basta che il locale vada bene per uno dei due. */
export function passes(i: Item, f: Filters, project: string) {
  if (!passCommon(i, f)) return false
  const projs = project === 'all' ? i.allProjects : [project]
  return projs.some((p) => {
    const l = i.by[p]
    if (!l) return false
    if (p === 'pole') return passPole(l, f)
    if (p === 'pasticceria') return passPastry(l, f)
    return true
  })
}

export function advancedCount(f: Filters, project: string) {
  let n = 0
  if (rangeOn(f.ppm)) n++
  if (f.floor !== 'all') n++
  if (f.availBy) n++
  if (f.noCommission) n++
  if (f.sources.length) n++
  if (f.photoOnly) n++
  if (project !== 'pasticceria') n += (rangeOn(f.ceiling) ? 1 : 0) + (f.sport !== 'all' ? 1 : 0)
  if (project !== 'pole')
    n += [f.offer !== 'all', rangeOn(f.ablose), f.kitchen, f.gastro, f.exhaust, f.grease, f.threePhase, f.shopfront, f.outdoor].filter(Boolean).length
  return n
}

export const anyFilter = (f: Filters, project: string) =>
  f.districts.length > 0 || f.postcodes.length > 0 || rangeOn(f.rent) || rangeOn(f.area) || advancedCount(f, project) > 0

export { coldRent }
