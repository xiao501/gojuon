/* 五十音手寫練習 — Service Worker（離線快取）
   - HTML/導覽請求：network-first（有網路就拿最新版，離線才用快取）→ 避免使用者卡在舊版
   - 其餘靜態資源：cache-first
   - API（/api/）：一律走網路（資料存 gojuon.db） */
var CACHE = 'gojuon-v3';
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

function isHTML(req) {
  if (req.mode === 'navigate') return true;
  var a = req.headers.get('accept') || '';
  return a.indexOf('text/html') >= 0;
}

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  if (req.url.indexOf('/api/') >= 0) return;              // API 不快取，走網路
  if (req.url.indexOf('goatcounter.com') >= 0 || req.url.indexOf('gc.zgo.at') >= 0) return;  // 統計不快取

  if (isHTML(req)) {                                       // 網頁：network-first
    e.respondWith(
      fetch(req).then(function (resp) {
        try { var cp = resp.clone(); caches.open(CACHE).then(function (c) { c.put(req, cp); }); } catch (_) {}
        return resp;
      }).catch(function () {
        return caches.match(req).then(function (r) { return r || caches.match('./index.html'); });
      })
    );
    return;
  }

  e.respondWith(                                           // 其餘資源：cache-first
    caches.match(req).then(function (r) {
      return r || fetch(req).then(function (resp) {
        try { var cp = resp.clone(); caches.open(CACHE).then(function (c) { c.put(req, cp); }); } catch (_) {}
        return resp;
      });
    })
  );
});
