/* Service worker de La Estrella: guarda solo la "cáscara" de la app (archivos estáticos).
   Nunca guarda respuestas de /api ni de /v (datos personales de menores). Para publicar una versión nueva, cambia CACHE. */
const CACHE = "estrella-v3";
const CASCARA = ["/", "/static/css/app.css", "/static/js/app.js", "/static/img/logo.png", "/static/img/icon-192.png", "/static/img/favicon.png", "/manifest.webmanifest"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(CASCARA)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/v/")) return;          // siempre a la red
  if (req.mode === "navigate") { e.respondWith(fetch(req).catch(() => caches.match("/"))); return; }
  if (url.pathname.startsWith("/static/") || url.pathname === "/manifest.webmanifest") {
    e.respondWith(caches.open(CACHE).then(async c => {
      const guardado = await c.match(req);
      const red = fetch(req).then(r => { if (r.ok) c.put(req, r.clone()); return r; }).catch(() => guardado);
      return guardado || red;
    }));
  }
});
