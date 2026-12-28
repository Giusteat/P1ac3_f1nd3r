import { useCallback, useEffect, useMemo, useState } from 'react'
import type { Dataset, Filters, Item, Listing, SortKey, View } from './types'
import { ago, isNew, rentForBudget, usePersonal, useRoute, withinBudget } from './lib'
import { DEFAULT_FILTERS, passes } from './filters'
import { ListingCard } from './components/ListingCard'
import { MapView } from './components/MapView'
import { Detail } from './components/Detail'
import { SyncPanel } from './components/SyncPanel'
import { FiltersPanel } from './components/FiltersPanel'

const SORTS: Record<SortKey, { label: string; fn: (a: Item, b: Item) => number }> = {
  recent: { label: 'Più recenti', fn: (a, b) => (b.l.first_seen ?? '').localeCompare(a.l.first_seen ?? '') },
  rent: { label: 'Affitto più basso', fn: (a, b) => (rentForBudget(a.l) ?? 1e9) - (rentForBudget(b.l) ?? 1e9) },
  ppm: { label: '€/m² più basso', fn: (a, b) => (a.l.price_per_m2 ?? 1e9) - (b.l.price_per_m2 ?? 1e9) },
  area: { label: 'Più grandi', fn: (a, b) => (b.l.area_m2 ?? 0) - (a.l.area_m2 ?? 0) },
}

const PROJECTS: { id: string; label: string }[] = [
  { id: 'all', label: 'Tutto' },
  { id: 'pole', label: 'Pole dance' },
  { id: 'pasticceria', label: 'Pasticceria' },
]

type LoadState = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ok'; data: Dataset }

/** Raggruppa gli annunci per locale: lo stesso annuncio trovato per due progetti diventa una voce sola. */
function buildItems(data: Dataset): Item[] {
  const groups = new Map<string, Listing[]>()
  for (const l of data.listings) {
    if (!withinBudget(l, data.profiles[l.profile]?.max_rent_eur)) continue
    groups.set(l.id, [...(groups.get(l.id) ?? []), l])
  }
  const order = (p: string) => (p === 'pole' ? 0 : 1)
  return [...groups.entries()].map(([id, ls]) => {
    ls.sort((a, b) => order(a.profile) - order(b.profile))
    const by = Object.fromEntries(ls.map((l) => [l.profile, l]))
    const valid = ls.filter((l) => !l.excluded_reason).map((l) => l.profile)
    // dati comuni: la versione più completa, con le foto e i prezzi di tutte
    const base = { ...ls[0] }
    for (const l of ls.slice(1)) for (const [k, v] of Object.entries(l)) if ((base as any)[k] == null && v != null) (base as any)[k] = v
    return {
      id, l: base, by,
      projects: valid,
      allProjects: ls.map((l) => l.profile),
      active: ls.some((l) => l.active),
      excluded: valid.length === 0,
    }
  })
}

export default function App() {
  const [load, setLoad] = useState<LoadState>({ status: 'loading' })
  const [project, selectedId, go] = useRoute('all')
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS)
  const [mobileView, setMobileView] = useState<'list' | 'map'>('list')
  const select = useCallback((id: string | null) => go(project, id), [go, project])
  const switchProject = useCallback((p: string) => go(p, null), [go])
  const { personal, toggleFavorite, setNote, markSeen, sync } = usePersonal()
  const [syncOpen, setSyncOpen] = useState(false)

  useEffect(() => {
    fetch(`./listings.json?t=${Date.now()}`)
      .then((r) => {
        if (!r.ok) throw new Error(`Il file dei dati ha risposto ${r.status}`)
        return r.json() as Promise<Dataset>
      })
      .then(async (data) => {
        // Solo anteprima: aggiunge il progetto pasticceria con annunci di esempio
        try {
          const r = await fetch(`./esempio-pasticceria.json?t=${Date.now()}`)
          if (r.ok) {
            const demo = (await r.json()) as Pick<Dataset, 'profiles' | 'listings'>
            data = { ...data, profiles: { ...data.profiles, ...demo.profiles }, listings: [...data.listings, ...demo.listings] }
          }
        } catch {
          /* niente esempio */
        }
        setLoad({ status: 'ok', data })
      })
      .catch((e: Error) => setLoad({ status: 'error', message: e.message }))
  }, [])

  const data = load.status === 'ok' ? load.data : null
  const items = useMemo(() => (data ? buildItems(data) : []), [data])

  // Locali del progetto scelto; in un progetto "escluso" vale per quel progetto
  const inProject = useMemo(
    () =>
      items
        .filter((i) => project === 'all' || i.by[project])
        .map((i) => (project === 'all' ? i : { ...i, excluded: !!i.by[project].excluded_reason, active: i.by[project].active })),
    [items, project],
  )

  const filtered = useMemo(() => inProject.filter((i) => passes(i, filters, project)), [inProject, filters, project])

  const counts = useMemo(
    () => ({
      all: filtered.filter((i) => i.active && !i.excluded).length,
      new: filtered.filter((i) => i.active && !i.excluded && isNew(i, personal)).length,
      favorites: filtered.filter((i) => personal.favorites[i.id]).length,
      archive: filtered.filter((i) => !i.active && !i.excluded).length,
      excluded: filtered.filter((i) => i.excluded).length,
    }),
    [filtered, personal],
  )

  const visible = useMemo(() => {
    const v = filters.view
    return filtered
      .filter((i) =>
        v === 'excluded' ? i.excluded
        : v === 'archive' ? !i.active && !i.excluded
        : v === 'favorites' ? !!personal.favorites[i.id]
        : v === 'new' ? i.active && !i.excluded && isNew(i, personal)
        : i.active && !i.excluded,
      )
      .sort(SORTS[filters.sort].fn)
  }, [filtered, filters.view, filters.sort, personal])

  const selected = useMemo(() => inProject.find((i) => i.id === selectedId) ?? null, [inProject, selectedId])
  const index = selected ? visible.findIndex((i) => i.id === selected.id) : -1
  const prevId = index > 0 ? visible[index - 1].id : null
  const nextId = index >= 0 && index < visible.length - 1 ? visible[index + 1].id : null
  useEffect(() => {
    if (selected) markSeen(selected.id)
  }, [selected, markSeen])

  const districts = useMemo(() => {
    const ps = Object.values(data?.profiles ?? {})
    return [...new Set(ps.flatMap((p) => Object.keys(p.postal_codes)))]
  }, [data])
  const sources = useMemo(() => {
    const n = new Map<string, number>()
    for (const i of inProject) n.set(i.l.source, (n.get(i.l.source) ?? 0) + 1)
    return [...n.entries()].sort((a, b) => b[1] - a[1]).map(([s]) => s)
  }, [inProject])

  const set = useCallback(<K extends keyof Filters>(k: K, v: Filters[K]) => setFilters((f) => ({ ...f, [k]: v })), [])
  const reset = useCallback(() => setFilters((f) => ({ ...DEFAULT_FILTERS, view: f.view, sort: f.sort })), [])
  const onSelect = useCallback((id: string) => select(id), [select])
  const closeDetail = useCallback(() => select(null), [select])
  const pinNew = useCallback((i: Item) => i.active && isNew(i, personal), [personal])
  const pinFav = useCallback((i: Item) => !!personal.favorites[i.id], [personal])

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
    new: 'Hai già aperto tutti gli annunci. I nuovi arrivano più volte al giorno.',
    favorites: 'Nessun preferito. Tocca il cuore su un annuncio per salvarlo qui.',
    archive: 'Nessun annuncio chiuso per ora. Quando un annuncio viene tolto dal sito resta qui, con il suo prezzo.',
    excluded: 'Nessun annuncio escluso. Qui finiscono solo vendite, annunci "cerco" e simili, ognuno con il motivo.',
  }

  return (
    <div className={`app view-${mobileView}${selected ? ' has-detail' : ''} project-${project}`}>
      <header className="top">
        <div className="brand">
          <h1>Place Finder</h1>
          <div className="projects" role="tablist" aria-label="Progetto">
            {PROJECTS.map((p) => (
              <button key={p.id} role="tab" aria-selected={p.id === project} className={`projects__b projects__b--${p.id}${p.id === project ? ' is-on' : ''}`} onClick={() => switchProject(p.id)}>
                {p.id !== 'all' && <span className={`dot dot--${p.id}`} aria-hidden>{p.id === 'pole' ? 'PO' : 'PA'}</span>}
                {p.label}
              </button>
            ))}
          </div>
        </div>
        <div className="top__side">
          <button className={`syncbtn syncbtn--${sync.status.state}`} onClick={() => setSyncOpen(true)}>
            {sync.config
              ? sync.status.state === 'error' ? 'Preferiti: errore di salvataggio' : 'Preferiti online'
              : 'Preferiti solo su questo dispositivo'}
          </button>
          <p className="status">Aggiornato {ago(data!.meta.updated_at)}.</p>
        </div>
      </header>

      <nav className="filters" aria-label="Filtri">
        <div className="filters__row">
          <div className="tabs" role="tablist" aria-label="Elenco">
            {VIEWS.map((v) => (
              <button key={v.id} role="tab" aria-selected={filters.view === v.id} className={filters.view === v.id ? 'is-on' : ''} onClick={() => set('view', v.id)}>
                {v.label} <span className="tabs__n">{v.n}</span>
              </button>
            ))}
          </div>
        </div>
        <FiltersPanel
          filters={filters} project={project} districts={districts} sources={sources} set={set} reset={reset}
          sort={
            <label className="sort">
              <span>Ordina</span>
              <select value={filters.sort} onChange={(e) => set('sort', e.target.value as SortKey)}>
                {Object.entries(SORTS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
              </select>
            </label>
          }
        />
      </nav>

      <main className="body">
        <section className="list-pane" aria-label="Annunci">
          {project !== 'pole' && (
            <p className="demo-note">Anteprima: gli annunci con fonte "Esempio" sono inventati e servono solo a vedere la struttura.</p>
          )}
          {visible.length === 0 ? (
            <div className="empty">
              <p>{emptyText[filters.view]}</p>
            </div>
          ) : (
            <ul className="cards">
              {visible.map((i) => (
                <ListingCard
                  key={i.id}
                  item={i}
                  project={project}
                  selected={i.id === selectedId}
                  isNew={i.active && isNew(i, personal)}
                  favorite={!!personal.favorites[i.id]}
                  onSelect={onSelect}
                  onFavorite={() => toggleFavorite(i.id)}
                />
              ))}
            </ul>
          )}
        </section>

        <section className="map-pane" aria-label="Mappa">
          <MapView
            items={visible}
            project={project}
            selected={selected}
            onSelect={onSelect}
            visibleKey={`${mobileView}-${!!selected}`}
            isNew={pinNew}
            isFavorite={pinFav}
          />
          <div className="legend" aria-hidden>
            {project !== 'pasticceria' && <span className="lg lg--pole">Pole</span>}
            {project !== 'pole' && <span className="lg lg--pasticceria">Pasticceria</span>}
            {project === 'all' && <span className="lg lg--both">Tutti e due</span>}
            <span className="lg lg--seen">Già visto</span>
            <span className="lg lg--fav">Preferito</span>
          </div>
        </section>

        {selected && (
          <aside className="detail-pane">
            <Detail
              item={selected}
              project={project}
              position={index >= 0 ? { index, total: visible.length } : null}
              onPrev={prevId ? () => select(prevId) : null}
              onNext={nextId ? () => select(nextId) : null}
              favorite={!!personal.favorites[selected.id]}
              note={personal.notes[selected.id] ?? ''}
              onFavorite={() => toggleFavorite(selected.id)}
              onNote={(n) => setNote(selected.id, n)}
              onClose={closeDetail}
            />
          </aside>
        )}
      </main>

      {syncOpen && (
        <SyncPanel
          config={sync.config}
          status={sync.status}
          favorites={Object.keys(personal.favorites).length}
          onConnect={(cfg) => sync.connect(cfg)}
          onSyncNow={sync.now}
          onClose={() => setSyncOpen(false)}
        />
      )}

      <div className="switch" role="group" aria-label="Vista">
        <button className={mobileView === 'list' ? 'is-on' : ''} aria-pressed={mobileView === 'list'} onClick={() => setMobileView('list')}>Lista</button>
        <button className={mobileView === 'map' ? 'is-on' : ''} aria-pressed={mobileView === 'map'} onClick={() => setMobileView('map')}>Mappa</button>
      </div>
    </div>
  )
}
