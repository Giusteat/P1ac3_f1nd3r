import { useCallback, useEffect, useMemo, useState } from 'react'
import type { Dataset, Filters, Listing, SortKey } from './types'
import { ago, isNew, useHashSelection, usePersonal } from './lib'
import { ListingCard } from './components/ListingCard'
import { MapView } from './components/MapView'
import { Detail } from './components/Detail'

const DEFAULT_FILTERS: Filters = {
  district: 'all',
  minScore: 0,
  maxRent: null,
  minArea: null,
  show: 'all',
  hideDiscarded: true,
  sort: 'score',
}

const SORTS: Record<SortKey, { label: string; fn: (a: Listing, b: Listing) => number }> = {
  score: { label: 'Punteggio', fn: (a, b) => (b.score ?? 0) - (a.score ?? 0) },
  recent: { label: 'Più recenti', fn: (a, b) => (b.first_seen ?? '').localeCompare(a.first_seen ?? '') },
  rent: { label: 'Affitto più basso', fn: (a, b) => (a.rent_eur ?? 1e9) - (b.rent_eur ?? 1e9) },
  ppm: { label: '€/m² più basso', fn: (a, b) => (a.price_per_m2 ?? 1e9) - (b.price_per_m2 ?? 1e9) },
  area: { label: 'Più grandi', fn: (a, b) => (b.area_m2 ?? 0) - (a.area_m2 ?? 0) },
}

type LoadState = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ok'; data: Dataset }

export default function App() {
  const [load, setLoad] = useState<LoadState>({ status: 'loading' })
  const [profileId, setProfileId] = useState<string>('pole')
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS)
  const [view, setView] = useState<'list' | 'map'>('list')
  const [selectedId, select] = useHashSelection()
  const { personal, setMark, setNote, markSeen } = usePersonal()

  useEffect(() => {
    fetch(`./listings.json?t=${Date.now()}`)
      .then((r) => {
        if (!r.ok) throw new Error(`Il file dei dati ha risposto ${r.status}`)
        return r.json() as Promise<Dataset>
      })
      .then((data) => {
        setLoad({ status: 'ok', data })
        const ids = Object.keys(data.profiles)
        if (ids.length && !ids.includes(profileId)) setProfileId(ids[0])
      })
      .catch((e: Error) => setLoad({ status: 'error', message: e.message }))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const data = load.status === 'ok' ? load.data : null
  const profile = data?.profiles[profileId]
  const all = useMemo(() => (data?.listings ?? []).filter((l) => l.profile === profileId), [data, profileId])

  const visible = useMemo(() => {
    const f = filters
    return all
      .filter((l) => f.district === 'all' || l.district === f.district)
      .filter((l) => (l.score ?? 0) >= f.minScore)
      .filter((l) => f.maxRent == null || l.rent_eur == null || l.rent_eur <= f.maxRent)
      .filter((l) => f.minArea == null || l.area_m2 == null || l.area_m2 >= f.minArea)
      .filter((l) => !(f.hideDiscarded && personal.marks[l.id] === 'discarded'))
      .filter((l) =>
        f.show === 'saved' ? !!personal.marks[l.id] && personal.marks[l.id] !== 'discarded'
        : f.show === 'new' ? isNew(l, personal)
        : true,
      )
      .sort((a, b) => Number(!a.active) - Number(!b.active) || SORTS[f.sort].fn(a, b))
  }, [all, filters, personal])

  const selected = useMemo(() => all.find((l) => l.id === selectedId) ?? null, [all, selectedId])
  useEffect(() => {
    if (selected) markSeen(selected.id)
  }, [selected, markSeen])

  const districts = profile ? Object.keys(profile.postal_codes) : []
  const counts = useMemo(() => {
    const good = all.filter((l) => (l.score ?? 0) >= 60 && l.active).length
    const fresh = all.filter((l) => isNew(l, personal)).length
    return { good, fresh }
  }, [all, personal])

  const set = useCallback(<K extends keyof Filters>(k: K, v: Filters[K]) => setFilters((f) => ({ ...f, [k]: v })), [])
  const onSelect = useCallback((id: string) => select(id), [select])
  const closeDetail = useCallback(() => select(null), [select])

  if (load.status === 'loading') return <div className="splash">Carico gli annunci…</div>
  if (load.status === 'error')
    return (
      <div className="splash">
        <p>Non riesco a leggere gli annunci. {load.message}.</p>
        <p className="muted">L'agente deve aver girato almeno una volta: controlla la scheda Actions del repository.</p>
      </div>
    )

  return (
    <div className={`app view-${view}${selected ? ' has-detail' : ''}`}>
      <header className="top">
        <div className="brand">
          <h1>Place Finder</h1>
          {Object.keys(data!.profiles).length > 1 ? (
            <select className="profile" value={profileId} onChange={(e) => setProfileId(e.target.value)} aria-label="Progetto">
              {Object.entries(data!.profiles).map(([id, p]) => <option key={id} value={id}>{p.name}</option>)}
            </select>
          ) : (
            <span className="profile">{profile?.name}</span>
          )}
        </div>
        <p className="status">
          {counts.good} spazi promettenti{counts.fresh ? `, ${counts.fresh} nuovi per te` : ''}. Agente aggiornato {ago(data!.meta.updated_at)}.
        </p>
      </header>

      <nav className="filters" aria-label="Filtri">
        <div className="chips" role="group" aria-label="Zona">
          {['all', ...districts].map((d) => (
            <button key={d} className={filters.district === d ? 'is-on' : ''} aria-pressed={filters.district === d} onClick={() => set('district', d)}>
              {d === 'all' ? 'Tutte le zone' : d}
            </button>
          ))}
        </div>
        <div className="controls">
          <label>
            <span>Mostra</span>
            <select value={filters.show} onChange={(e) => set('show', e.target.value as Filters['show'])}>
              <option value="all">Tutti</option>
              <option value="new">Nuovi per me</option>
              <option value="saved">I miei (salvati, contattati, visite)</option>
            </select>
          </label>
          <label>
            <span>Punteggio minimo</span>
            <select value={filters.minScore} onChange={(e) => set('minScore', Number(e.target.value))}>
              <option value={0}>Qualsiasi</option>
              <option value={40}>40+</option>
              <option value={60}>60+ promettenti</option>
              <option value={80}>80+ da vedere</option>
            </select>
          </label>
          <label>
            <span>Affitto massimo</span>
            <select value={filters.maxRent ?? ''} onChange={(e) => set('maxRent', e.target.value ? Number(e.target.value) : null)}>
              <option value="">Nessun limite</option>
              {[1500, 2000, 2500, 3000, 3500, 4000].map((v) => <option key={v} value={v}>{v.toLocaleString('it-IT')} €</option>)}
            </select>
          </label>
          <label>
            <span>Almeno</span>
            <select value={filters.minArea ?? ''} onChange={(e) => set('minArea', e.target.value ? Number(e.target.value) : null)}>
              <option value="">Qualsiasi m²</option>
              {[60, 80, 100, 120, 150].map((v) => <option key={v} value={v}>{v} m²</option>)}
            </select>
          </label>
          <label>
            <span>Ordina per</span>
            <select value={filters.sort} onChange={(e) => set('sort', e.target.value as SortKey)}>
              {Object.entries(SORTS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
            </select>
          </label>
          <label className="check">
            <input type="checkbox" checked={!filters.hideDiscarded} onChange={(e) => set('hideDiscarded', !e.target.checked)} />
            <span>Mostra scartati</span>
          </label>
        </div>
      </nav>

      <main className="body">
        <section className="list-pane" aria-label="Annunci">
          <p className="count">{visible.length === all.length ? `${all.length} annunci` : `${visible.length} di ${all.length} annunci`}</p>
          {visible.length === 0 ? (
            <div className="empty">
              <p>Nessuno spazio con questi filtri.</p>
              <button className="btn" onClick={() => setFilters(DEFAULT_FILTERS)}>Togli i filtri</button>
            </div>
          ) : (
            <ul className="cards">
              {visible.map((l) => (
                <ListingCard
                  key={l.id}
                  listing={l}
                  selected={l.id === selectedId}
                  isNew={isNew(l, personal)}
                  mark={personal.marks[l.id]}
                  onSelect={onSelect}
                />
              ))}
            </ul>
          )}
        </section>

        <section className="map-pane" aria-label="Mappa">
          <MapView listings={visible} selected={selected} onSelect={onSelect} visibleKey={`${view}-${!!selected}`} />
          <div className="legend" aria-hidden>
            <span className="v-top">80+</span>
            <span className="v-buono">60+</span>
            <span className="v-forse">40+</span>
            <span className="v-no">sotto</span>
            <span className="legend__approx">tratteggio: zona approssimativa</span>
          </div>
        </section>

        {selected && (
          <aside className="detail-pane">
            <Detail
              listing={selected}
              mark={personal.marks[selected.id]}
              note={personal.notes[selected.id] ?? ''}
              onMark={(m) => setMark(selected.id, m)}
              onNote={(n) => setNote(selected.id, n)}
              onClose={closeDetail}
            />
          </aside>
        )}
      </main>

      <div className="switch" role="group" aria-label="Vista">
        <button className={view === 'list' ? 'is-on' : ''} aria-pressed={view === 'list'} onClick={() => setView('list')}>Lista</button>
        <button className={view === 'map' ? 'is-on' : ''} aria-pressed={view === 'map'} onClick={() => setView('map')}>Mappa</button>
      </div>
    </div>
  )
}
