export type Verdict = 'top' | 'buono' | 'forse' | 'no'

export interface Listing {
  id: string
  url: string
  source: string
  title: string
  profile: string
  kind?: string | null
  title_original?: string | null
  postal_code: string | null
  district: string | null
  address: string | null
  area_m2: number | null
  rent_eur: number | null
  rent_type: 'kalt' | 'warm' | null
  rent_cold_eur?: number | null
  service_charges_eur?: number | null
  rent_warm_eur?: number | null
  vat_extra?: boolean | null
  price_per_m2: number | null
  available_from: string | null
  floor: string | null
  ceiling_height_m: number | null
  commission: boolean | null
  image: string | null
  offer_type?: string | null
  excluded_reason?: string | null
  sport_use?: 'possibile' | 'escluso' | 'non_detto' | null
  // pasticceria
  kitchen?: boolean | null          // cucina o impianti gastro presenti
  gastro_license?: boolean | null   // licenza / uso gastro già autorizzato
  exhaust?: boolean | null          // cappa e scarico fumi (Abluft)
  grease_trap?: boolean | null      // separatore di grassi (Fettabscheider)
  three_phase?: boolean | null      // corrente trifase (Starkstrom)
  shopfront?: boolean | null        // vetrina su strada
  outdoor?: boolean | null          // spazio esterno
  ablose_eur?: number | null        // buonuscita
  hourly_eur?: number | null        // prezzo a ore (cucine condivise)
  also_on?: { source: string; url: string }[]
  description: string
  lat: number | null
  lng: number | null
  location_precise: boolean
  score: number | null
  verdict: Verdict | null
  summary: string | null
  pros: string[]
  cons: string[]
  questions_de: string[]
  contact_message_de: string | null
  analyzed_by: string | null
  first_seen: string | null
  last_seen: string | null
  active: boolean
}

export interface ProfileInfo {
  name: string
  short?: string
  postal_codes: Record<string, string[]>
  area_m2: { min: number | null; ideal: number | null; max: number | null }
  max_rent_eur: number | null
}

export interface Dataset {
  meta: { updated_at?: string; last_run?: Record<string, unknown> }
  profiles: Record<string, ProfileInfo>
  listings: Listing[]
}

/** Quello che la persona decide su un annuncio: resta salvato nel browser. */
export interface Personal {
  favorites: Record<string, true>
  notes: Record<string, string>
  seen: Record<string, true>
  /** orario dell'ultima modifica di ogni voce ("favorites:<id>"), serve a unire più dispositivi */
  stamps?: Record<string, number>
}

export type SortKey = 'recent' | 'rent' | 'ppm' | 'area'
export type View = 'all' | 'new' | 'favorites' | 'archive' | 'excluded'

export type Range = [number | null, number | null]

/** Un locale: può interessare uno o più progetti (lo stesso annuncio trovato per pole e per pasticceria). */
export interface Item {
  id: string
  l: Listing                       // versione con i dati comuni
  by: Record<string, Listing>      // versione di ogni progetto (riassunto, pro e contro, campi propri)
  projects: string[]               // progetti per cui il locale è valido (non escluso)
  allProjects: string[]
  active: boolean
  excluded: boolean
}

export interface Filters {
  view: View
  districts: string[]              // vuoto = tutte
  postcodes: string[]              // CAP scelti, vuoto = tutti
  rent: Range
  area: Range
  sort: SortKey
  // avanzati comuni
  ppm: Range
  floor: 'all' | 'terra' | 'sotto' | 'alto'
  availBy: string                  // aaaa-mm-gg, vuoto = qualsiasi
  noCommission: boolean
  sources: string[]                // vuoto = tutte
  photoOnly: boolean
  // pole
  ceiling: Range
  sport: 'all' | 'not_excluded' | 'yes'
  // pasticceria
  offer: 'all' | 'affitto' | 'cessione' | 'ore'
  ablose: Range
  kitchen: boolean
  gastro: boolean
  exhaust: boolean
  grease: boolean
  threePhase: boolean
  shopfront: boolean
  outdoor: boolean
}
