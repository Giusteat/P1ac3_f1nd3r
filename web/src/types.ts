export type Verdict = 'top' | 'buono' | 'forse' | 'no'

export interface Listing {
  id: string
  url: string
  source: string
  title: string
  profile: string
  postal_code: string | null
  district: string | null
  address: string | null
  area_m2: number | null
  rent_eur: number | null
  rent_type: 'kalt' | 'warm' | null
  price_per_m2: number | null
  available_from: string | null
  floor: string | null
  ceiling_height_m: number | null
  commission: boolean | null
  image: string | null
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
export type Mark = 'saved' | 'contacted' | 'visit' | 'discarded'

export interface Personal {
  marks: Record<string, Mark>
  notes: Record<string, string>
  seen: Record<string, true>
}

export type SortKey = 'score' | 'rent' | 'ppm' | 'area' | 'recent'

export interface Filters {
  district: string | 'all'
  minScore: number
  maxRent: number | null
  minArea: number | null
  show: 'all' | 'saved' | 'new'
  hideDiscarded: boolean
  sort: SortKey
}
