// Service worker minimo: l'app si apre anche offline con gli ultimi annunci scaricati.
const CACHE = 'place-finder-v1'

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['./', './index.html', './manifest.webmanifest', './icon.svg'])))
  self.skipWaiting()
})

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))),
  )
  self.clients.claim()
})

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== location.origin) return
  // Dati e pagina: prima la rete (per avere gli annunci nuovi), poi la cache
  if (url.pathname.endsWith('listings.json') || e.request.mode === 'navigate') {
    e.respondWith(
      fetch(e.request)
        .then((r) => {
          const copy = r.clone()
          caches.open(CACHE).then((c) => c.put(url.pathname.endsWith('listings.json') ? './listings.json' : e.request, copy))
          return r
        })
        .catch(() => caches.match(url.pathname.endsWith('listings.json') ? './listings.json' : e.request)),
    )
    return
  }
  // File statici con hash: prima la cache
  e.respondWith(
    caches.match(e.request).then(
      (hit) =>
        hit ||
        fetch(e.request).then((r) => {
          const copy = r.clone()
          caches.open(CACHE).then((c) => c.put(e.request, copy))
          return r
        }),
    ),
  )
})
