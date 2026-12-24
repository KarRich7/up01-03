const files = ["index.html", "style.css", "app.js", "jsQR.js", "jsQR-LICENSE.txt", "VERSION", "icon-192.png", "icon-512.png", "manifest.webmanifest"];
const prefix = 'contour-03-' + self.registration.scope;
const current = prefix + '1f0844c6a9';
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(current);
    await cache.addAll(files.map(name => new Request('./'+name, {cache:'reload'})));
    await self.skipWaiting();
  })());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(prefix) && key!==current) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || !request.url.startsWith(self.registration.scope)) return;
  const name = new URL(request.url).pathname.slice(new URL(self.registration.scope).pathname.length) || 'index.html';
  if (!files.includes(name)) return;
  event.respondWith((async () => {
    const cache = await caches.open(current);
    return await cache.match('./'+name) || fetch(request);
  })());
});
