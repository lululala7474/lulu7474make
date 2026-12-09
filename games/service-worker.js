/* 오프라인 게임 모음 - Service Worker
   한 번 열면 모든 게임 파일을 기기에 저장해서 인터넷 없이도 실행됩니다.
   파일을 수정하면 CACHE_VERSION 숫자를 올려 주세요. */
const CACHE_VERSION = 'offline-games-v1';
const FILES = ['./', './index.html', './common.css', './icon.svg', './manifest.webmanifest', './sw-register.js',
  './snake.html', './memory.html', './omok.html', './slide.html'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE_VERSION).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
// 캐시 우선, 인터넷이 되면 뒤에서 새 파일로 갱신
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== self.location.origin) return;
  e.respondWith(caches.match(req, { ignoreSearch: true }).then((cached) => {
    const net = fetch(req).then((res) => {
      if (res && res.ok) { const copy = res.clone(); caches.open(CACHE_VERSION).then((c) => c.put(req, copy)); }
      return res;
    }).catch(() => cached || caches.match('./index.html'));
    return cached || net;
  }));
});
