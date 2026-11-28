// Service worker do Revela: deixa o app instalável e abre a interface
// mesmo se o servidor estiver desligado (aí a página avisa para iniciá-lo).
const CACHE = 'revela-v4';
const SHELL = [
  '/', '/manifest.webmanifest',
  '/static/icons/icon.svg', '/static/icons/icon-192.png', '/static/icons/icon-512.png',
  '/static/fonts/bricolage-grotesque-latin.woff2', '/static/fonts/jetbrains-mono-latin.woff2',
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;                 // uploads/processamento nunca passam pelo cache
  const url = new URL(req.url);
  // status e fila são sempre ao vivo; resultados de imagens NUNCA vão para o cache (disco)
  if (url.pathname === '/status' || url.pathname.startsWith('/tarefas')) return;

  if (url.origin !== location.origin) return;     // o app não depende de nada externo

  // rede primeiro (pega atualizações), cache como reserva
  e.respondWith(
    fetch(req).then(res => {
      if (res.ok) {
        const copia = res.clone();
        caches.open(CACHE).then(c => c.put(req, copia));
      }
      return res;
    }).catch(() => caches.match(req))
  );
});
