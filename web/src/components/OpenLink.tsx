export function OpenLink({ url, source }: { url: string; source: string }) {
  return (
    <a
      className="openlink"
      href={url}
      target="_blank"
      rel="noreferrer"
      onClick={(e) => e.stopPropagation()}
      aria-label={`Apri l'annuncio su ${source}`}
      title={`Apri su ${source}`}
    >
      <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden>
        <path d="M8 16L17 7M9.5 7H17v7.5" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </a>
  )
}
