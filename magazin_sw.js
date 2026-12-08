// Кэш каталога для магазинов: страница и данные — сначала сеть, фото — из памяти.
// Тяжёлое (сотни фото) НЕ качается при установке: только по кнопке и в фоне (П-073).
// Ключи в кэше — адреса (строками): запрос-навигацию нельзя отдавать в fetch() заново (08.12).
// Копию ответа делаем сразу, в том же шаге, где пришёл ответ: позже браузер уже читает тело (08.12).
var CACHE = 'mz-v3';
var INDEX = self.registration.scope + 'index.html';
var PIXEL = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
self.addEventListener('install', function (e) { self.skipWaiting(); });
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.map(function (k) { if (k.indexOf('mz-') === 0 && k !== CACHE) return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
function say(m) { self.clients.matchAll().then(function (cs) { cs.forEach(function (c) { c.postMessage(m); }); }); }
function store(url, res) {
  if (!(res && res.ok) || res.type !== 'basic') return;
  var copy = res.clone();
  caches.open(CACHE).then(function (c) { return c.put(url, copy).catch(function () {}); });
}
function networkFirst(req) {
  var url = req.url;
  return fetch(url, { credentials: 'same-origin' }).then(function (r) {
    store(url, r); return r;
  }).catch(function () {
    return caches.match(url).then(function (m) { return m || caches.match(INDEX); });
  });
}
function cacheFirst(req) {
  var url = req.url;
  return caches.match(url).then(function (m) {
    if (m) return m;
    return fetch(url, { credentials: 'same-origin' }).then(function (r) {
      store(url, r); return r;
    }).catch(function () { return new Response('', { status: 200, headers: { 'Content-Type': 'image/gif' } }); });
  });
}
self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var u;
  try { u = new URL(req.url); } catch (err) { return; }
  if (u.origin !== self.location.origin) return;
  if (/\.(jpg|jpeg|png|webp|svg|woff2|css|js)$/i.test(u.pathname)) { e.respondWith(cacheFirst(req)); return; }
  e.respondWith(networkFirst(req));
});
self.addEventListener('message', function (e) {
  var d = e.data || {}, port = e.ports && e.ports[0];
  if (d.t === 'check') {
    caches.open(CACHE).then(function (c) {
      return Promise.all(d.urls.map(function (u) { return c.match(u).then(function (m) { return m ? 1 : 0; }); }));
    }).then(function (a) {
      var have = a.reduce(function (x, y) { return x + y; }, 0);
      if (port) port.postMessage({ have: have, total: d.urls.length }); else say({ t: 'check', have: have, total: d.urls.length });
    });
    return;
  }
  if (d.t === 'precache') {
    var urls = (d.urls || []).slice(), done = 0, total = urls.length, i = 0, last = 0;
    caches.open(CACHE).then(function (c) {
      function tick() { var now = Date.now(); if (now - last > 250) { last = now; say({ t: 'prog', tag: d.tag, done: done, total: total }); } }
      function finish() { say({ t: 'prog', tag: d.tag, done: total, total: total }); say({ t: 'done', tag: d.tag, done: total, total: total }); if (port) port.postMessage({ t: 'done', tag: d.tag, done: total, total: total }); }
      function next() {
        if (i >= urls.length) { finish(); return; }
        var u = urls[i++];
        c.match(u).then(function (m) {
          if (m) return null;
          return fetch(u, { credentials: 'same-origin' }).then(function (r) { store(u, r); }).catch(function () {});
        }).then(function () { done++; tick(); next(); });
      }
      for (var k = 0; k < 4; k++) next();
    });
  }
});
