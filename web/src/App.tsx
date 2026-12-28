import { useCallback, useEffect, useMemo, useState } from 'react'
import type { Dataset, Filters, Listing, SortKey, View } from './types'
import { ago, isExcluded, isNew, pkey, rentForBudget, usePersonal, useRoute, withinBudget } from './lib'
import { ListingCard } from './components/ListingCard'
import { MapView } from './components/MapView'
import { Detail } from './components/Detail'

const DEFAULT_FILTERS: Filters = { view: 'all', district: 'all', maxRent: null, minArea: null, sport: 'all', offer: 'all', kitchenOnly: false, sort: 'recent' }

const OFFER_OF = (l: Listing) => (l.offer_type === 'cessione_attivita' ? 'cessione' : l.offer_type === 'affitto_a_ore' ? 'ore' : 'affitto')

const SORTS: Record<SortKey, { label: string; fn: (a: Listing, b: Listing) => number }> = {
  recent: { label: 'Più recenti', fn: (a, b) => (b.first_seen ?? '').localeCompare(a.first_seen ?? '') },
  rent: { label: 'Affitto più basso', fn: (a, b) => (rentForBudget(a) ?? 1e9) - (rentForBudget(b) ?? 1e9) },
  ppm: { label: '€/m² più basso', fn: (a, b) => (a.price_per_m2 ?? 1e9) - (b.price_per_m2 ?? 1e9) },
  area: { label: 'Più grandi', fn: (a, b) => (b.area_m2 ?? 0) - (a.area_m2 ?? 0) },
}

type LoadState = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ok'; data: Dataset }

export default function App() {
  const [load, setLoad] = useState<LoadState>({ status: 'loading' })
  const [profileId, selectedId, go] = useRoute('pole')
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS)
  const [mobileView, setMobileView] = useState<'list' | 'map'>('list')
  const select = useCallback((id: string | null) => go(profileId, id), [go, profileId])
  const switchProfile = useCallback(
    (p: string) => {
      setFilters((f) => ({ ...DEFAULT_FILTERS, view: f.view === 'excluded' ? 'all' : f.view }))
      go(p, null)
    },
    [go],
  )
  const { personal, toggleFavorite, setNote, markSeen } = usePersonal()

  useEffect(() => {
    fetch(`./listings.json?t=${Date.now()}`)
      .then((r) => {
        if (!r.ok) throw new Error(`Il file dei dati ha risposto ${r.status}`)
        return r.json() as Promise<Dataset>
      })
      .then((data) => {
        setLoad({ status: 'ok', data })
        const ids = Object.keys(data.profiles)
        if (ids.length && !ids.includes(profileId)) go(ids[0], null)
      })
      .catch((e: Error) => setLoad({ status: 'error', message: e.message }))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const data = load.status === 'ok' ? load.data : null
  const profile = data?.profiles[profileId]
  const all = useMemo(
    () =>
      (data?.listings ?? []).filter(
        (l) => l.profile === profileId && withinBudget(l, data?.profiles[profileId]?.max_rent_eur),
      ),
    [data, profileId],
  )

  const counts = useMemo(
    () => ({
      all: all.filter((l) => l.active && !isExcluded(l)).length,
      new: all.filter((l) => l.active && !isExcluded(l) && isNew(l, personal)).length,
      favorites: all.filter((l) => personal.favorites[pkey(l)]).length,
      archive: all.filter((l) => !l.active && !isExcluded(l)).length,
      excluded: all.filter((l) => isExcluded(l)).length,
    }),
    [all, personal],
  )

  const visible = useMemo(() => {
    const f = filters
    return all
      .filter((l) =>
        f.view === 'excluded' ? isExcluded(l)
        : f.view === 'archive' ? !l.active && !isExcluded(l)
        : f.view === 'favorites' ? !!personal.favorites[pkey(l)]
        : f.view === 'new' ? l.active && !isExcluded(l) && isNew(l, personal)
        : l.active && !isExcluded(l),
      )
      .filter((l) => f.district === 'all' || l.district === f.district)
      .filter((l) => withinBudget(l, f.maxRent))
      .filter((l) => f.minArea == null || l.area_m2 == null || l.area_m2 >= f.minArea)
      .filter((l) => f.sport === 'all' || (f.sport === 'yes' ? l.sport_use === 'possibile' : l.sport_use !== 'escluso'))
      .filter((l) => f.offer === 'all' || OFFER_OF(l) === f.offer)
      .filter((l) => !f.kitchenOnly || l.kitchen === true)
      .sort(SORTS[f.sort].fn)
  }, [all, filters, personal])

  const selected = useMemo(() => all.find((l) => l.id === selectedId) ?? null, [all, selectedId])
  // Le frecce del dettaglio seguono l'ordine della lista che stai guardando
  const index = selected ? visible.findIndex((l) => l.id === selected.id) : -1
  const prevId = index > 0 ? visible[index - 1].id : null
  const nextId = index >= 0 && index < visible.length - 1 ? visible[index + 1].id : null
  useEffect(() => {
    if (selected) markSeen(pkey(selected))
  }, [selected, markSeen])

  const districts = profile ? Object.keys(profile.postal_codes) : []
  const set = useCallback(<K extends keyof Filters>(k: K, v: Filters[K]) => setFilters((f) => ({ ...f, [k]: v })), [])
  const onSelect = useCallback((id: string) => select(id), [select])
  const closeDetail = useCallback(() => select(null), [select])
  const pinNew = useCallback((l: Listing) => l.active && isNew(l, personal), [personal])
  const pinFav = useCallback((l: Listing) => !!personal.favorites[pkey(l)], [personal])
  // Lo stesso locale è interessante anche per un altro progetto?
  const alsoFor = useMemo(() => {
    const m = new Map<string, string[]>()
    for (const l of data?.listings ?? []) {
      if (!l.active || isExcluded(l)) continue
      m.set(l.id, [...(m.get(l.id) ?? []), l.profile])
    }
    return (l: Listing) =>
      (m.get(l.id) ?? []).filter((p) => p !== l.profile).map((p) => data?.profiles[p]?.short ?? data?.profiles[p]?.name ?? p)
  }, [data])

  if (load.status === 'loading') return <div className="splash">Carico gli annunci…</div>
  if (load.status === 'error')
    return (
      <div className="splash">
        <p>Non riesco a leggere gli annunci. {load.message}.</p>
        <p className="muted">L'agente deve aver girato almeno una volta: controlla la scheda Actions del repository.</p>
      </div>
    )

  const VIEWS: { id: View; label: string; n: number }[] = [
    { id: 'all', label: 'Tutti', n: counts.all },
    { id: 'new', label: 'Nuovi', n: counts.new },
    { id: 'favorites', label: 'Preferiti', n: counts.favorites },
    { id: 'archive', label: 'Archivio', n: counts.archive },
    { id: 'excluded', label: 'Esclusi', n: counts.excluded },
  ]

  const emptyText: Record<View, string> = {
    all: 'Nessun annuncio con questi filtri.',
    new: 'Hai già aperto tutti gli annunci. I nuovi arrivano 4 volte al giorno.',
    favorites: 'Nessun preferito. Tocca il cuore su un annuncio per salvarlo qui.',
    archive: 'Nessun annuncio chiuso per ora. Quando un annuncio viene tolto dal sito resta qui, con il suo prezzo.',
    excluded: profileId === 'pasticceria'
      ? "Nessun annuncio escluso. Qui finiscono solo vendite, annunci \"cerco\" e postazioni in coworking, ognuno con il motivo."
      : "Nessun annuncio escluso. Qui finiscono solo vendite, annunci \"cerco\", postazioni in coworking e affitti a ore, ognuno con il motivo.",
  }

  return (
    <div className={`app view-${mobileView}${selected ? ' has-detail' : ''}`}>
      <header className="top">
        <div className="brand">
          <h1>Place Finder</h1>
          {Object.keys(data!.profiles).length > 1 ? (
            <div className="projects" role="tablist" aria-label="Progetto">
              {Object.entries(data!.profiles).map(([id, p]) => (
                <button key={id} role="tab" aria-selected={id === profileId} className={id === profileId ? 'is-on' : ''} onClick={() => switchProfile(id)}>
                  {p.short ?? p.name}
                </button>
              ))}
            </div>
          ) : (
            <span className="profile">{profile?.name}</span>
          )}
        </div>
        <p className="status">Locali in affitto a {districts.join(', ')}. Aggiornato {ago(data!.meta.updated_at)}.</p>
      </header>

      <nav className="filters" aria-label="Filtri">
        <div className="tabs" role="tablist" aria-label="Elenco">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              role="tab"
              aria-selected={filters.view === v.id}
              className={filters.view === v.id ? 'is-on' : ''}
              onClick={() => set('view', v.id)}
            >
              {v.label} <span className="tabs__n">{v.n}</span>
            </button>
          ))}
        </div>
        <div className="controls">
          <label>
            <span>Zona</span>
            <select value={filters.district} onChange={(e) => set('district', e.target.value)}>
              <option value="all">Tutte</option>
              {districts.map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
          </label>
          <label>
            <span>Affitto max</span>
            <select value={filters.maxRent ?? ''} onChange={(e) => set('maxRent', e.target.value ? Number(e.target.value) : null)}>
              <option value="">Fino a 4.000 €</option>
              {[1500, 2000, 2500, 3000, 3500].map((v) => <option key={v} value={v}>{v.toLocaleString('it-IT')} €</option>)}
            </select>
          </label>
          <label>
            <span>Almeno</span>
            <select value={filters.minArea ?? ''} onChange={(e) => set('minArea', e.target.value ? Number(e.target.value) : null)}>
              <option value="">Qualsiasi m²</option>
              {[60, 80, 100, 120, 150].map((v) => <option key={v} value={v}>{v} m²</option>)}
            </select>
          </label>
          {profileId === 'pasticceria' && (
            <>
              <label>
                <span>Tipo di offerta</span>
                <select value={filters.offer} onChange={(e) => set('offer', e.target.value as Filters['offer'])}>
                  <option value="all">Tutte</option>
                  <option value="affitto">Affitto</option>
                  <option value="cessione">Cessione con buonuscita</option>
                  <option value="ore">Cucina a ore</option>
                </select>
              </label>
              <label className="check">
                <input type="checkbox" checked={filters.kitchenOnly} onChange={(e) => set('kitchenOnly', e.target.checked)} />
                <span>Solo con cucina</span>
              </label>
            </>
          )}
          {profileId === 'pole' && <label>
            <span>Uso sportivo</span>
            <select value={filters.sport} onChange={(e) => set('sport', e.target.value as Filters['sport'])}>
              <option value="all">Tutti</option>
              <option value="not_excluded">Non escluso</option>
              <option value="yes">Solo se dichiarato possibile</option>
            </select>
          </label>}
          <label>
            <span>Ordina per</span>
            <select value={filters.sort} onChange={(e) => set('sort', e.target.value as SortKey)}>
              {Object.entries(SORTS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
            </select>
          </label>
        </div>
      </nav>

      <main className="body">
        <section className="list-pane" aria-label="Annunci">
          {visible.length === 0 ? (
            <div className="empty">
              <p>{emptyText[filters.view]}</p>
              {(filters.district !== 'all' || filters.maxRent || filters.minArea || filters.sport !== 'all' || filters.offer !== 'all' || filters.kitchenOnly) && (
                <button className="btn" onClick={() => setFilters((f) => ({ ...DEFAULT_FILTERS, view: f.view }))}>Togli i filtri</button>
              )}
            </div>
          ) : (
            <ul className="cards">
              {visible.map((l) => (
                <ListingCard
                  key={l.id}
                  listing={l}
                  selected={l.id === selectedId}
                  isNew={l.active && isNew(l, personal)}
                  favorite={!!personal.favorites[pkey(l)]}
                  alsoFor={alsoFor(l)}
                  onSelect={onSelect}
                  onFavorite={() => toggleFavorite(pkey(l))}
                />
              ))}
            </ul>
          )}
        </section>

        <section className="map-pane" aria-label="Mappa">
          <MapView
            listings={visible}
            selected={selected}
            onSelect={onSelect}
            visibleKey={`${mobileView}-${!!selected}`}
            isNew={pinNew}
            isFavorite={pinFav}
          />
          <div className="legend" aria-hidden>
            <span className="lg lg--new">Nuovo</span>
            <span className="lg lg--fav">Preferito</span>
            <span className="lg">Già visto</span>
          </div>
        </section>

        {selected && (
          <aside className="detail-pane">
            <Detail
              listing={selected}
              position={index >= 0 ? { index, total: visible.length } : null}
              onPrev={prevId ? () => select(prevId) : null}
              onNext={nextId ? () => select(nextId) : null}
              favorite={!!personal.favorites[pkey(selected)]}
              note={personal.notes[pkey(selected)] ?? ''}
              alsoFor={alsoFor(selected)}
              onFavorite={() => toggleFavorite(pkey(selected))}
              onNote={(n) => setNote(pkey(selected), n)}
              onClose={closeDetail}
            />
          </aside>
        )}
      </main>

      <div className="switch" role="group" aria-label="Vista">
        <button className={mobileView === 'list' ? 'is-on' : ''} aria-pressed={mobileView === 'list'} onClick={() => setMobileView('list')}>Lista</button>
        <button className={mobileView === 'map' ? 'is-on' : ''} aria-pressed={mobileView === 'map'} onClick={() => setMobileView('map')}>Mappa</button>
      </div>
    </div>
  )
}
