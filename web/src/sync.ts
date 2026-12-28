/**
 * Preferiti, note e "già visto" salvati online in un repository GitHub privato,
 * così sono gli stessi su ogni computer e sul telefono. Gratis.
 *
 * Ogni modifica ha un orario (stamps): unendo due dispositivi vince sempre la modifica più recente,
 * anche quando togli un cuore. I dati vecchi senza orario si uniscono (non si perde niente).
 */
import type { Personal } from './types'

export interface SyncConfig {
  repo: string // es. "Giusteat/place-finder-preferiti"
  token: string
}

const CFG_KEY = 'place-finder:sync:v1'
const FILE = 'preferiti.json'

export function loadConfig(): SyncConfig | null {
  try {
    const raw = localStorage.getItem(CFG_KEY)
    return raw ? (JSON.parse(raw) as SyncConfig) : null
  } catch {
    return null
  }
}

export function saveConfig(cfg: SyncConfig | null) {
  try {
    if (cfg) localStorage.setItem(CFG_KEY, JSON.stringify(cfg))
    else localStorage.removeItem(CFG_KEY)
  } catch {
    /* niente */
  }
}

type Field = 'favorites' | 'notes' | 'seen'
const FIELDS: Field[] = ['favorites', 'notes', 'seen']

/** Le voci salvate prima dei progetti multipli erano tutte della palestra: diventano "pole/<id>". */
export function normalize(p: Partial<Personal>): Personal {
  const fix = (k: string) => (k.includes('/') ? k : `pole/${k}`)
  const map = (rec: Record<string, any> = {}) => Object.fromEntries(Object.entries(rec).map(([k, v]) => [fix(k), v]))
  const stamps = Object.fromEntries(
    Object.entries(p.stamps ?? {}).map(([k, v]) => {
      const i = k.indexOf(':')
      return [`${k.slice(0, i)}:${fix(k.slice(i + 1))}`, v]
    }),
  )
  return { favorites: map(p.favorites), notes: map(p.notes), seen: map(p.seen), stamps }
}

/** Unisce due stati: per ogni voce vince la modifica più recente; senza orario si tiene ciò che c'è. */
export function merge(a0: Personal, b0: Personal): Personal {
  const a = normalize(a0)
  const b = normalize(b0)
  const out: Personal = { favorites: {}, notes: {}, seen: {}, stamps: {} }
  for (const f of FIELDS) {
    const keys = new Set([...Object.keys(a[f] ?? {}), ...Object.keys(b[f] ?? {}),
      ...Object.keys(a.stamps ?? {}).filter((k) => k.startsWith(f + ':')).map((k) => k.slice(f.length + 1)),
      ...Object.keys(b.stamps ?? {}).filter((k) => k.startsWith(f + ':')).map((k) => k.slice(f.length + 1))])
    for (const id of keys) {
      const sk = `${f}:${id}`
      const ta = a.stamps?.[sk] ?? 0
      const tb = b.stamps?.[sk] ?? 0
      const va = (a[f] as Record<string, unknown>)?.[id]
      const vb = (b[f] as Record<string, unknown>)?.[id]
      let v: unknown
      if (ta === 0 && tb === 0) v = va ?? vb // dati vecchi: unione
      else v = ta >= tb ? va : vb // vince il più recente (anche se è una rimozione)
      if (v !== undefined && v !== '' && v !== false) (out[f] as Record<string, unknown>)[id] = v
      const t = Math.max(ta, tb)
      if (t) out.stamps![sk] = t
    }
  }
  return out
}

function b64encode(s: string) {
  return btoa(String.fromCharCode(...new TextEncoder().encode(s)))
}
function b64decode(s: string) {
  const bin = atob(s.replace(/\n/g, ''))
  return new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0)))
}

async function api(cfg: SyncConfig, method: string, body?: unknown) {
  return fetch(`https://api.github.com/repos/${cfg.repo}/contents/${FILE}`, {
    method,
    headers: {
      Authorization: `Bearer ${cfg.token}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: 'no-store',
  })
}

export class SyncError extends Error {}

async function readRemote(cfg: SyncConfig): Promise<{ data: Personal | null; sha: string | null }> {
  const r = await api(cfg, 'GET')
  if (r.status === 404) {
    // il file non esiste ancora (primo collegamento) oppure il repository non è raggiungibile
    const repo = await fetch(`https://api.github.com/repos/${cfg.repo}`, { headers: { Authorization: `Bearer ${cfg.token}` } })
    if (!repo.ok) throw new SyncError('Repository non trovato: controlla il nome e che il codice abbia accesso a quel repository.')
    return { data: null, sha: null }
  }
  if (r.status === 401) throw new SyncError('Codice di accesso non valido o scaduto.')
  if (r.status === 403) throw new SyncError('Il codice non ha il permesso di leggere questo repository.')
  if (!r.ok) throw new SyncError(`GitHub ha risposto ${r.status}.`)
  const j = await r.json()
  return { data: JSON.parse(b64decode(j.content)) as Personal, sha: j.sha }
}

/** Unisce lo stato locale con quello online e salva il risultato online. Restituisce lo stato unito. */
export async function syncNow(cfg: SyncConfig, local: Personal): Promise<Personal> {
  for (let attempt = 0; attempt < 2; attempt++) {
    const { data, sha } = await readRemote(cfg)
    const merged = data ? merge(local, data) : merge(local, { favorites: {}, notes: {}, seen: {}, stamps: {} })
    if (data && JSON.stringify(merged) === JSON.stringify(merge(data, data))) return merged // niente da caricare
    const r = await api(cfg, 'PUT', {
      message: 'Preferiti aggiornati',
      content: b64encode(JSON.stringify(merged, null, 1)),
      ...(sha ? { sha } : {}),
    })
    if (r.ok) return merged
    if (r.status === 409 || r.status === 422) continue // un altro dispositivo ha salvato nel frattempo: riprova
    if (r.status === 403) throw new SyncError('Il codice non ha il permesso di scrivere: serve "Contents: Read and write".')
    throw new SyncError(`GitHub ha risposto ${r.status} durante il salvataggio.`)
  }
  throw new SyncError('Salvataggio non riuscito, riprova tra poco.')
}
