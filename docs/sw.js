// Réseau d'abord (données toujours fraîches), cache en secours (consultation hors ligne).
const CACHE = "etf-base-v16";
const CORE = ["./", "index.html", "data.json", "manifest.webmanifest", "icon-192.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  // data.json : toujours revalidé auprès du serveur (jamais la copie du cache HTTP du navigateur).
  const net = new URL(req.url).pathname.endsWith("data.json") ? fetch(req, {cache: "no-cache"}) : fetch(req);
  e.respondWith(net.then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  }).catch(() => caches.match(req).then(r => r || caches.match("index.html"))));
});
