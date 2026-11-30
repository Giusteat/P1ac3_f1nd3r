// Copia i dati dell'agente (../data/listings.json) dentro l'app prima di avviarla o pubblicarla.
import { copyFileSync, existsSync } from 'node:fs'

const from = new URL('../../data/listings.json', import.meta.url)
const to = new URL('../public/listings.json', import.meta.url)
if (existsSync(from)) {
  copyFileSync(from, to)
  console.log('listings.json copiato in web/public')
} else {
  console.warn('Nessun data/listings.json: l\'app partirà vuota')
}
