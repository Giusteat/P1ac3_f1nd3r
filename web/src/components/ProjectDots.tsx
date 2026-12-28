const ABBR: Record<string, string> = { pole: 'PO', pasticceria: 'PA' }
const NAME: Record<string, string> = { pole: 'Pole dance', pasticceria: 'Pasticceria' }

export function ProjectDots({ projects }: { projects: string[] }) {
  return (
    <span className="dots" aria-label={`Valido per: ${projects.map((p) => NAME[p] ?? p).join(', ')}`}>
      {projects.map((p) => (
        <span key={p} className={`dot dot--${p}`} title={NAME[p] ?? p} aria-hidden>{ABBR[p] ?? p.slice(0, 2).toUpperCase()}</span>
      ))}
    </span>
  )
}
