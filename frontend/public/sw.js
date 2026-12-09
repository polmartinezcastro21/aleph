// Trabajador de la app instalable: guarda los archivos de la web para que abra rápido.
// Los datos (/api) siempre se piden a la red: nunca se muestran cifras viejas.
const CACHE = 'cartera-v1'

self.addEventListener('install', () => self.skipWaiting())

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))),
  )
  self.clients.claim()
})

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) {
    return // la red, sin guardar nada
  }
  // Primero la red (así se ve siempre la última versión); si no hay conexión, lo guardado.
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        if (response.ok) {
          const copy = response.clone()
          caches.open(CACHE).then((c) => c.put(event.request, copy))
        }
        return response
      })
      .catch(() => caches.match(event.request).then((r) => r || caches.match('/'))),
  )
})
