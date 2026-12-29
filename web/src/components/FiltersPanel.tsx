import { useState, type ReactNode } from 'react'
import type { Filters, Range } from '../types'
import { ABLOSE_MAX, AREA_MAX, CEIL_MAX, PPM_MAX, RENT_MAX, advancedCount, anyFilter, DEFAULT_FILTERS } from '../filters'
import { RangeSlider } from './RangeSlider'

const nf = new Intl.NumberFormat('it-IT')
const eur = (n: number) => `${nf.format(n)} €`
const k = (n: number) => (n >= 1000 ? `${nf.format(n / 1000)}k €` : `${n} €`)

interface Props {
  filters: Filters
  project: string
  districts: string[]
  zoneCaps: Record<string, string[]>
  sources: string[]
  set: <K extends keyof Filters>(k: K, v: Filters[K]) => void
  reset: () => void
  sort: ReactNode
}

function Toggle({ on, label, onClick }: { on: boolean; label: string; onClick: () => void }) {
  return (
    <button type="button" className={`chip${on ? ' is-on' : ''}`} aria-pressed={on} onClick={onClick}>{label}</button>
  )
}

export function FiltersPanel({ filters: f, project, districts, zoneCaps, sources, set, reset, sort }: Props) {
  const [open, setOpen] = useState(false)
  const nAdv = advancedCount(f, project)
  const toggleIn = (key: 'districts' | 'sources' | 'postcodes', v: string) =>
    set(key, f[key].includes(v) ? f[key].filter((x) => x !== v) : [...f[key], v])
  const showPole = project !== 'pasticceria'
  const showPastry = project !== 'pole'

  return (
    <div className="fpanel">
      <div className="fbase">
        <div className="fgroup">
          <span className="flabel">Zona</span>
          <div className="chips">
            {districts.map((d) => (
              <Toggle
                key={d}
                on={f.districts.includes(d)}
                label={d}
                onClick={() => {
                  const off = f.districts.includes(d)
                  toggleIn('districts', d)
                  // spegnendo una zona si tolgono anche i suoi CAP
                  if (off) set('postcodes', f.postcodes.filter((c) => !(zoneCaps[d] ?? []).includes(c)))
                }}
              />
            ))}
          </div>
          <div className="chips chips--cap" aria-label="CAP">
            {(f.districts.length ? f.districts : districts).flatMap((d) => zoneCaps[d] ?? []).map((c) => (
              <Toggle key={c} on={f.postcodes.includes(c)} label={c} onClick={() => toggleIn('postcodes', c)} />
            ))}
          </div>
        </div>
        <RangeSlider label="Affitto" value={f.rent} min={0} max={RENT_MAX} step={100} format={eur} onChange={(r: Range) => set('rent', r)} />
        <RangeSlider label="Superficie" value={f.area} min={0} max={AREA_MAX} step={10} format={(n) => `${n} m²`} openEnd onChange={(r) => set('area', r)} />
        <div className="fbase__end">
          <button type="button" className={`advbtn${open ? ' is-open' : ''}`} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
            Filtri avanzati{nAdv > 0 && <span className="advbtn__n">{nAdv}</span>}
          </button>
          {anyFilter(f, project) && <button type="button" className="linkbtn" onClick={reset}>Togli i filtri</button>}
          {sort}
        </div>
      </div>

      {open && (
        <div className="fadv">
          <section>
            <h3>{project === 'all' ? 'Per tutti e due' : 'Generali'}</h3>
            <RangeSlider label="Prezzo al m²" value={f.ppm} min={0} max={PPM_MAX} step={1} format={(n) => `${n} €/m²`} openEnd onChange={(r) => set('ppm', r)} />
            <div className="fgroup">
              <span className="flabel">Piano</span>
              <div className="chips">
                {([['all', 'Qualsiasi'], ['terra', 'Piano terra'], ['sotto', 'Seminterrato'], ['alto', 'Piani alti']] as const).map(([v, t]) => (
                  <Toggle key={v} on={f.floor === v} label={t} onClick={() => set('floor', v)} />
                ))}
              </div>
            </div>
            <label className="fgroup">
              <span className="flabel">Disponibile entro</span>
              <input type="date" value={f.availBy} onChange={(e) => set('availBy', e.target.value)} />
            </label>
            <div className="fgroup">
              <span className="flabel">Fonte</span>
              <div className="chips">
                {sources.map((s) => <Toggle key={s} on={f.sources.includes(s)} label={s} onClick={() => toggleIn('sources', s)} />)}
              </div>
            </div>
            <div className="chips">
              <Toggle on={f.noCommission} label="Senza provvigione" onClick={() => set('noCommission', !f.noCommission)} />
              <Toggle on={f.photoOnly} label="Solo con foto" onClick={() => set('photoOnly', !f.photoOnly)} />
            </div>
          </section>

          {showPole && (
            <section className="fadv--pole">
              <h3><span className="dot dot--pole" aria-hidden>PO</span> Pole dance</h3>
              <RangeSlider label="Soffitto" value={f.ceiling} min={2} max={CEIL_MAX} step={0.1} format={(n) => `${n.toFixed(1).replace('.', ',')} m`} openEnd onChange={(r) => set('ceiling', r)} />
              <div className="fgroup">
                <span className="flabel">Uso sportivo</span>
                <div className="chips">
                  {([['all', 'Tutti'], ['not_excluded', 'Non escluso'], ['yes', 'Dichiarato possibile']] as const).map(([v, t]) => (
                    <Toggle key={v} on={f.sport === v} label={t} onClick={() => set('sport', v)} />
                  ))}
                </div>
              </div>
            </section>
          )}

          {showPastry && (
            <section className="fadv--pasticceria">
              <h3><span className="dot dot--pasticceria" aria-hidden>PA</span> Pasticceria</h3>
              <div className="fgroup">
                <span className="flabel">Tipo di offerta</span>
                <div className="chips">
                  {([['all', 'Tutte'], ['affitto', 'Affitto'], ['cessione', 'Cessione'], ['ore', 'Cucina a ore']] as const).map(([v, t]) => (
                    <Toggle key={v} on={f.offer === v} label={t} onClick={() => set('offer', v)} />
                  ))}
                </div>
              </div>
              <RangeSlider label="Buonuscita" value={f.ablose} min={0} max={ABLOSE_MAX} step={5000} format={k} openEnd onChange={(r) => set('ablose', r)} />
              <div className="fgroup">
                <span className="flabel">Deve avere</span>
                <div className="chips">
                  <Toggle on={f.kitchen} label="Cucina" onClick={() => set('kitchen', !f.kitchen)} />
                  <Toggle on={f.gastro} label="Uso gastro autorizzato" onClick={() => set('gastro', !f.gastro)} />
                  <Toggle on={f.exhaust} label="Cappa" onClick={() => set('exhaust', !f.exhaust)} />
                  <Toggle on={f.grease} label="Separatore di grassi" onClick={() => set('grease', !f.grease)} />
                  <Toggle on={f.threePhase} label="Trifase" onClick={() => set('threePhase', !f.threePhase)} />
                  <Toggle on={f.shopfront} label="Vetrina" onClick={() => set('shopfront', !f.shopfront)} />
                  <Toggle on={f.outdoor} label="Spazio esterno" onClick={() => set('outdoor', !f.outdoor)} />
                </div>
              </div>
            </section>
          )}
          <p className="fadv__note">
            Le barre da–a non nascondono gli annunci senza quel dato. "Deve avere" mostra solo gli annunci dove la cosa è scritta.
            {project === 'all' && ' In "Tutto" i filtri di un progetto valgono solo per i suoi annunci.'}
          </p>
        </div>
      )}
    </div>
  )
}

export { DEFAULT_FILTERS }
