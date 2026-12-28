import { useEffect, useRef, useState } from 'react'
import type { Listing } from '../types'
import { MISSING, SPORT_LABEL, ago, coldRent, date, euro, meters, ppm, sqm } from '../lib'
import { Heart } from './Heart'
import { OpenLink } from './OpenLink'

interface Props {
  listing: Listing
  position: { index: number; total: number } | null
  onPrev: (() => void) | null
  onNext: (() => void) | null
  favorite: boolean
  note: string
  alsoFor?: string[]
  onFavorite: () => void
  onNote: (note: string) => void
  onClose: () => void
}

const dash = (v: string | null | undefined) => v ?? MISSING
const yesno = (v: boolean | null | undefined) => (v == null ? MISSING : v ? 'Sì' : 'No')
const yesClass = (v: boolean | null | undefined) => (v === true ? 'good' : '')

export function Detail({ listing: l, position, onPrev, onNext, favorite, note, alsoFor = [], onFavorite, onNote, onClose }: Props) {
  const [copied, setCopied] = useState(false)
  const [imgOk, setImgOk] = useState(true)
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    closeRef.current?.focus()
    setCopied(false)
    setImgOk(true)
  }, [l.id])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
      const typing = (e.target as HTMLElement)?.tagName === 'TEXTAREA'
      if (typing) return
      if (e.key === 'ArrowRight' && onNext) onNext()
      if (e.key === 'ArrowLeft' && onPrev) onPrev()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose, onNext, onPrev])

  const paneTop = useRef<HTMLElement>(null)
  useEffect(() => {
    paneTop.current?.closest('.detail-pane')?.scrollTo({ top: 0 })
  }, [l.id])

  const copy = async () => {
    if (!l.contact_message_de) return
    try {
      await navigator.clipboard.writeText(l.contact_message_de)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  const vat = l.vat_extra ? <small className="vat"> + IVA</small> : null

  return (
    <article className="detail" aria-labelledby="detail-title" ref={paneTop}>
      <header className="detail__head">
        <button ref={closeRef} className="btn-icon" onClick={onClose} aria-label="Chiudi">
          <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden><path d="M5 5l10 10M15 5L5 15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
        </button>
        <span className="pager">
          <button className="btn-icon" onClick={onPrev ?? undefined} disabled={!onPrev} aria-label="Annuncio precedente">
            <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden><path d="M12.5 4.5L7 10l5.5 5.5" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </button>
          {position && <span className="pager__n">{position.index + 1} di {position.total}</span>}
          <button className="btn-icon" onClick={onNext ?? undefined} disabled={!onNext} aria-label="Annuncio successivo">
            <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden><path d="M7.5 4.5L13 10l-5.5 5.5" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </button>
        </span>
        <span className="detail__actions">
          <Heart on={favorite} onToggle={onFavorite} />
          <OpenLink url={l.url} source={l.source} />
        </span>
      </header>

      <div className="detail__intro">
        {l.excluded_reason && (
          <p className="closed-note">Escluso dall'elenco: {l.excluded_reason.toLowerCase()}. Se l'agente ha sbagliato, il locale è comunque qui.</p>
        )}
        {!l.active && (
          <p className="closed-note">Annuncio chiuso{l.last_seen ? `, visto l'ultima volta il ${date(l.last_seen)}` : ''}. Resta qui come riferimento di prezzo.</p>
        )}
        <p className="detail__src">{l.source}, {ago(l.first_seen)}</p>
        <h2 id="detail-title">{l.kind ?? l.title}</h2>
        {l.also_on && l.also_on.length > 0 && (
          <p className="detail__also">
            Anche su{' '}
            {l.also_on.map((x, i) => (
              <span key={x.url}>
                {i > 0 && ', '}
                <a href={x.url} target="_blank" rel="noreferrer">{x.source}</a>
              </span>
            ))}
          </p>
        )}
        {alsoFor.length > 0 && <p className="detail__also">Interessante anche per: {alsoFor.join(', ')}</p>}
        <p className="detail__where">
          {l.address && l.postal_code && l.address.includes(l.postal_code)
            ? l.address
            : [l.address, [l.postal_code, l.district].filter(Boolean).join(' ')].filter(Boolean).join(', ')}
        </p>
      </div>

      {l.image && imgOk && (
        <img className="detail__img" src={l.image} alt="" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
      )}

      <dl className="facts">
        <div><dt>Affitto freddo</dt><dd>{dash(euro(coldRent(l)))}{coldRent(l) != null && vat}</dd></div>
        <div><dt>Affitto caldo</dt><dd>{dash(euro(l.rent_warm_eur ?? null))}{l.rent_warm_eur != null && vat}</dd></div>
        {l.profile === 'pasticceria' && l.offer_type === 'cessione_attivita' && (
          <div><dt>Buonuscita</dt><dd>{dash(euro(l.ablose_eur ?? null))}</dd></div>
        )}
        {l.profile === 'pasticceria' && l.offer_type === 'affitto_a_ore' && (
          <div><dt>Prezzo a ore</dt><dd>{l.hourly_eur != null ? `${euro(l.hourly_eur)}/ora` : MISSING}</dd></div>
        )}
        <div><dt>Superficie</dt><dd>{dash(sqm(l.area_m2))}</dd></div>
        <div><dt>Prezzo al m²</dt><dd>{dash(ppm(l.price_per_m2))}</dd></div>
        {l.profile === 'pasticceria' ? (
          <>
            <div><dt>Cucina</dt><dd className={yesClass(l.kitchen)}>{yesno(l.kitchen)}</dd></div>
            <div><dt>Uso gastro autorizzato</dt><dd className={yesClass(l.gastro_license)}>{yesno(l.gastro_license)}</dd></div>
            <div><dt>Cappa e scarico fumi</dt><dd className={yesClass(l.exhaust)}>{yesno(l.exhaust)}</dd></div>
            <div><dt>Separatore di grassi</dt><dd className={yesClass(l.grease_trap)}>{yesno(l.grease_trap)}</dd></div>
            <div><dt>Corrente trifase</dt><dd className={yesClass(l.three_phase)}>{yesno(l.three_phase)}</dd></div>
            <div><dt>Vetrina su strada</dt><dd>{yesno(l.shopfront)}</dd></div>
            <div><dt>Spazio esterno</dt><dd>{yesno(l.outdoor)}</dd></div>
          </>
        ) : (
          <div><dt>Soffitto</dt><dd>{dash(meters(l.ceiling_height_m))}</dd></div>
        )}
        <div><dt>Piano</dt><dd>{dash(l.floor)}</dd></div>
        <div><dt>Disponibile</dt><dd>{dash(l.available_from)}</dd></div>
        {l.profile === 'pole' && (
          <div><dt>Uso sportivo</dt><dd className={l.sport_use === 'escluso' ? 'bad' : l.sport_use === 'possibile' ? 'good' : ''}>{SPORT_LABEL[l.sport_use ?? 'non_detto']}</dd></div>
        )}
        <div><dt>Provvigione</dt><dd>{l.commission == null ? MISSING : l.commission ? 'Sì' : 'No'}</dd></div>
      </dl>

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

      <label className="note detail__block">
        <h3>Le tue note</h3>
        <textarea value={note} onChange={(e) => onNote(e.target.value)} placeholder="Es. chiamato il 4/12, soffitto ok, vicini sopra" rows={3} />
      </label>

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
    </article>
  )
}
