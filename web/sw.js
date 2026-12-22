// webphira offline cache. Bump VERSION to invalidate static cache on updates.
var VERSION = 'v6';
var STATIC_CACHE = 'phira-static-' + VERSION;
var RUNTIME_CACHE = 'phira-runtime-' + VERSION;
var API_CACHE = 'phira-api-' + VERSION;

self.addEventListener('install', function (e) {
  e.waitUntil(
    fetch('precache.json', { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : []; })
      .then(function (list) {
        return caches.open(STATIC_CACHE).then(function (cache) {
          return Promise.all(list.map(function (url) {
            return cache.add(url).catch(function () {});
          }));
        });
      })
      .catch(function () {})
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        if (k.indexOf('phira-') === 0 && k.slice(-VERSION.length) !== VERSION) return caches.delete(k);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

function cacheFirst(req, cacheName) {
  return caches.open(cacheName).then(function (cache) {
    return cache.match(req, { ignoreSearch: false }).then(function (hit) {
      if (hit) return hit;
      return fetch(req).then(function (resp) {
        if (resp && resp.ok) cache.put(req, resp.clone());
        return resp;
      });
    });
  });
}

function networkFirst(req, cacheName) {
  return caches.open(cacheName).then(function (cache) {
    return fetch(req).then(function (resp) {
      if (resp && resp.ok) cache.put(req, resp.clone());
      return resp;
    }).catch(function (err) {
      return cache.match(req).then(function (hit) {
        if (hit) return hit;
        throw err;
      });
    });
  });
}

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url;
  try { url = new URL(req.url); } catch (err) { return; }

  if (url.origin === self.location.origin) {
    if (req.mode === 'navigate') {
      e.respondWith(networkFirst(req, STATIC_CACHE).catch(function () {
        return caches.match('/', { ignoreSearch: true });
      }));
      return;
    }
    if (url.pathname === '/sw.js' || url.pathname === '/precache.json') return;
    if (url.pathname === '/__proxy') {
      // Chart files behind the proxy are immutable; cache them for offline play.
      e.respondWith(cacheFirst(req, RUNTIME_CACHE));
      return;
    }
    e.respondWith(cacheFirst(req, STATIC_CACHE));
    return;
  }

  // Official API: fresh when online, last good response when offline.
  if (/(^|\.)5wyxi\.com$/.test(url.hostname) || /(^|\.)phira\.(cn|moe)$/.test(url.hostname)) {
    e.respondWith(networkFirst(req, API_CACHE));
  }
});
