import { useState } from 'react'
import type { SyncConfig } from '../sync'
import type { SyncStatus } from '../lib'
import { ago } from '../lib'

interface Props {
  config: SyncConfig | null
  status: SyncStatus
  favorites: number
  onConnect: (cfg: SyncConfig | null) => void
  onSyncNow: () => void
  onClose: () => void
}

export function SyncPanel({ config, status, favorites, onConnect, onSyncNow, onClose }: Props) {
  const [repo, setRepo] = useState(config?.repo ?? 'Giusteat/place-finder-preferiti')
  const [token, setToken] = useState('')

  return (
    <div className="modal" role="dialog" aria-modal="true" aria-labelledby="sync-title" onClick={onClose}>
      <div className="modal__box" onClick={(e) => e.stopPropagation()}>
        <h2 id="sync-title">Preferiti su tutti i dispositivi</h2>
        {config ? (
          <>
            <p>
              Questo dispositivo è collegato a <strong>{config.repo}</strong>. Cuori, note e annunci già visti sono gli stessi su
              ogni computer e telefono collegato.
            </p>
            <p className={`sync-status sync-status--${status.state}`}>
              {status.state === 'syncing' && 'Salvataggio in corso…'}
              {status.state === 'ok' && `Salvato online ${ago(new Date(status.at).toISOString())}. Preferiti: ${favorites}.`}
              {status.state === 'error' && `Non riuscito: ${status.message}`}
            </p>
            <div className="modal__actions">
              <button className="btn btn--primary" onClick={onSyncNow}>Porta i preferiti online ora</button>
              <button className="btn" onClick={() => onConnect(null)}>Scollega questo dispositivo</button>
            </div>
          </>
        ) : (
          <>
            <p>
              Oggi i preferiti ({favorites}) sono salvati solo in questo browser. Collegalo al tuo repository privato e verranno
              caricati online, insieme a quelli degli altri dispositivi.
            </p>
            <label className="field">
              <span>Repository privato</span>
              <input value={repo} onChange={(e) => setRepo(e.target.value.trim())} autoComplete="off" />
            </label>
            <label className="field">
              <span>Codice di accesso GitHub</span>
              <input value={token} onChange={(e) => setToken(e.target.value.trim())} type="password" placeholder="github_pat_…" autoComplete="off" />
            </label>
            <p className="muted small">Il codice resta salvato solo in questo browser e serve solo per quel repository.</p>
            <div className="modal__actions">
              <button className="btn btn--primary" disabled={!repo.includes('/') || token.length < 20} onClick={() => onConnect({ repo, token })}>
                Collega e porta online
              </button>
              <button className="btn" onClick={onClose}>Chiudi</button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
