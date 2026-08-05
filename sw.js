/* 五十音手寫練習 — Service Worker（離線快取）
   API 一律走網路（資料存 gojuon.db），其餘資源 cache-first。 */
var CACHE = 'gojuon-v1';
var ASSETS = ['./', './index.html', './icon.svg', './manifest.json'];

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(ASSETS); }));
  self.skipWaiting();
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.map(function (k) { if (k !== CACHE) return caches.delete(k); }));
  }));
  self.clients.claim();
});

self.addEventListener('fetch', function (e) {
  if (e.request.method !== 'GET') return;
  if (e.request.url.indexOf('/api/') >= 0) return; // API 不快取，交給瀏覽器走網路
  e.respondWith(
    caches.match(e.request).then(function (r) {
      return r || fetch(e.request).then(function (resp) {
        try { var cp = resp.clone(); caches.open(CACHE).then(function (c) { c.put(e.request, cp); }); } catch (_) {}
        return resp;
      }).catch(function () { return caches.match('./index.html'); });
    })
  );
});
