import { useEffect, useRef, useState } from 'react'
import type { Listing, Mark } from '../types'
import { MARK_LABEL, VERDICT_LABEL, ago, euro, ppm, sqm } from '../lib'
import { CeilingGauge, ScorePole } from './Gauges'

interface Props {
  listing: Listing
  mark: Mark | undefined
  note: string
  onMark: (mark: Mark | null) => void
  onNote: (note: string) => void
  onClose: () => void
}

const MARKS: Mark[] = ['saved', 'contacted', 'visit', 'discarded']

export function Detail({ listing: l, mark, note, onMark, onNote, onClose }: Props) {
  const [copied, setCopied] = useState(false)
  const [imgOk, setImgOk] = useState(true)
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    closeRef.current?.focus()
    setCopied(false)
    setImgOk(true)
  }, [l.id])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const copy = async () => {
    if (!l.contact_message_de) return
    try {
      await navigator.clipboard.writeText(l.contact_message_de)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  const byAi = l.analyzed_by?.startsWith('ai:')

  return (
    <article className="detail" aria-labelledby="detail-title">
      <header className="detail__head">
        <button ref={closeRef} className="btn-icon" onClick={onClose} aria-label="Chiudi">
          <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden><path d="M5 5l10 10M15 5L5 15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
        </button>
        <span className="detail__src">
          {l.source}, trovato {ago(l.first_seen)}
        </span>
      </header>

      {l.image && imgOk && (
        <img className="detail__img" src={l.image} alt="" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
      )}

      <div className="detail__hero">
        <ScorePole score={l.score} verdict={l.verdict} size="lg" />
        <div>
          <p className={`verdict v-${l.verdict ?? 'no'}`}>{VERDICT_LABEL[l.verdict ?? 'no']}</p>
          <h2 id="detail-title">{l.title}</h2>
          <p className="detail__where">
            {[l.address, [l.postal_code, l.district].filter(Boolean).join(' ')].filter(Boolean).join(', ')}
            {!l.location_precise && <span className="muted"> (posizione sulla mappa approssimativa)</span>}
          </p>
        </div>
      </div>

      <dl className="facts">
        <div><dt>Superficie</dt><dd>{sqm(l.area_m2)}</dd></div>
        <div><dt>Affitto{l.rent_type ? ` (${l.rent_type === 'kalt' ? 'freddo' : 'caldo'})` : ''}</dt><dd>{euro(l.rent_eur)}</dd></div>
        <div><dt>Prezzo al m²</dt><dd>{ppm(l.price_per_m2)}</dd></div>
        <div><dt>Disponibile</dt><dd>{l.available_from ?? '–'}</dd></div>
        <div><dt>Piano</dt><dd>{l.floor ?? '–'}</dd></div>
        <div><dt>Provvigione</dt><dd>{l.commission == null ? '–' : l.commission ? 'Sì' : 'No'}</dd></div>
      </dl>

      <CeilingGauge height={l.ceiling_height_m} />

      {l.summary && <p className="detail__summary">{l.summary}</p>}

      <div className="procon">
        {l.pros.length > 0 && (
          <section>
            <h3>A favore</h3>
            <ul className="list list--pro">{l.pros.map((p) => <li key={p}>{p}</li>)}</ul>
          </section>
        )}
        {l.cons.length > 0 && (
          <section>
            <h3>Contro e incognite</h3>
            <ul className="list list--con">{l.cons.map((c) => <li key={c}>{c}</li>)}</ul>
          </section>
        )}
      </div>
      <p className="detail__by muted">
        {byAi
          ? `Valutato dall'agente con ${l.analyzed_by!.slice(3)}.`
          : "Valutato a regole. L'agente lo rianalizza con l'AI al prossimo giro."}
      </p>

      <section className="detail__block">
        <h3>Il tuo stato</h3>
        <div className="seg" role="group" aria-label="Stato">
          {MARKS.map((m) => (
            <button key={m} className={mark === m ? 'is-on' : ''} aria-pressed={mark === m} onClick={() => onMark(mark === m ? null : m)}>
              {MARK_LABEL[m]}
            </button>
          ))}
        </div>
        <label className="note">
          <span>Note</span>
          <textarea value={note} onChange={(e) => onNote(e.target.value)} placeholder="Es. visto il 4/12, soffitto ok, vicini sopra" rows={3} />
        </label>
      </section>

      {l.questions_de.length > 0 && (
        <section className="detail__block">
          <h3>Da chiedere al proprietario</h3>
          <ul className="list list--q" lang="de">{l.questions_de.map((q) => <li key={q}>{q}</li>)}</ul>
        </section>
      )}

      {l.contact_message_de && (
        <section className="detail__block">
          <h3>Messaggio per chiedere una visita</h3>
          <pre className="message" lang="de">{l.contact_message_de}</pre>
          <button className="btn" onClick={copy}>{copied ? 'Messaggio copiato' : 'Copia il messaggio'}</button>
        </section>
      )}

      <footer className="detail__foot">
        <a className="btn btn--primary" href={l.url} target="_blank" rel="noreferrer">
          Apri l'annuncio su {l.source}
        </a>
      </footer>
    </article>
  )
}
