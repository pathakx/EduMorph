const CACHE_NAME = 'edumorph-v1';
const STATIC_ASSETS = ['/', '/index.html', '/src/index.css'];

self.addEventListener('install', e => {
    e.waitUntil(caches.open(CACHE_NAME).then(c => c.addAll(STATIC_ASSETS)));
});

self.addEventListener('fetch', e => {
    // Cache-first for GET requests; network-only for API calls
    if (e.request.url.includes('/api/')) return;
    e.respondWith(
        caches.match(e.request).then(cached => cached || fetch(e.request))
    );
});
