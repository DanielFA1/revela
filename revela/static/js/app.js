// Revela — interface. Sem frameworks e sem build: é só editar e recarregar.
// Textos ficam em i18n.js (t('chave')).
'use strict';

const STATUS = JSON.parse(document.getElementById('status-ia').textContent);
const $ = id => document.getElementById(id);
const kb = b => b > 1048576 ? (b / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1024)) + ' KB';
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const PROP = { '1:1': 1, '4:3': 4/3, '3:4': 3/4, '3:2': 3/2, '2:3': 2/3, '16:9': 16/9, '9:16': 9/16, '4:5': 4/5 };
const LOSSY = ['JPEG', 'WEBP', 'AVIF'];
const METODO_NOME = { realesrgan: 'Real-ESRGAN', fsrcnn: 'FSRCNN', classico: 'Lanczos' };
const UPLOADS_SIMULTANEOS = 3;   // o servidor tem a própria fila; aqui só limitamos a banda
const POLL_MS = 400;

const st = {
  formato: 'PNG', escala: 1, metodo: 'realesrgan', prop: '', redim: '',
  rot: 0, fh: false, fv: false, fundo: '', bordaLados: 'todos', bordaCor: 'auto',
  propModo: 'cortar', marca: '', marcaPos: 'br', marcaCor: '#ffffff',
};
// item: { id, file, url, preview, img, w, h, nome, status, prog, etapa, posicao, result, erro, corte, tarefa, xhr }
let itens = [];
let selId = null;
let rodando = false;
let cancelando = false;
let pdfResult = null;
let seq = 0;

// ================= status da IA =================
let temRostos = false, temFundo = false;
const metodoOk = { realesrgan: STATUS.realesrgan.disponivel, fsrcnn: STATUS.fsrcnn.disponivel, classico: true };

function nota(el, s, okKey) {
  if (!s.disponivel) {
    el.className = 'note na';
    if (STATUS.executavel) el.textContent = t('ia.exe');
    else el.innerHTML = `${esc(t('ia.instale'))}<code>pip install ${esc(s.instalar)}</code>`;
    return false;
  }
  if (!s.baixado) { el.className = 'note dl'; el.textContent = t('ia.baixa', { mb: s.mb }); return true; }
  el.className = 'note'; el.textContent = t(okKey); return true;
}
function notas() {
  temRostos = nota($('n-rostos'), STATUS.rostos, 'ia.ok.rostos');
  temFundo = nota($('n-fundo'), STATUS.fundo, 'ia.ok.fundo');
  $('rostos').disabled = !temRostos;
  $('fundo-on').disabled = !temFundo;
  notaMetodo();
  const d = STATUS.dispositivo || {};
  const algumaIA = STATUS.realesrgan.disponivel || STATUS.rostos.disponivel || STATUS.fundo.disponivel;
  $('n-dev').hidden = !algumaIA;
  $('n-dev').className = 'note dev' + (d.gpu ? ' gpu' : '');
  $('n-dev').textContent = d.gpu ? t('ia.gpu', { d: d.torch !== 'CPU' ? d.torch : d.onnx }) : t('ia.cpu');
}
function notaMetodo() {
  const el = $('n-metodo');
  if (st.metodo === 'classico') { el.className = 'note'; el.textContent = t('ia.ok.classico'); return; }
  nota(el, STATUS[st.metodo], 'ia.ok.' + st.metodo);
}
document.querySelectorAll('#seg-metodo button').forEach(b => { b.disabled = !metodoOk[b.dataset.v]; });
st.metodo = ['realesrgan', 'fsrcnn', 'classico'].find(m => metodoOk[m]);
document.querySelector(`#seg-metodo [data-v="${st.metodo}"]`).classList.add('on');

// ================= controles =================
// Tudo o que o usuário escolhe vive em `st` (botões de opção e paletas de cor) ou nos
// próprios campos do formulário (CAMPOS). `estado()` tira uma foto disso e
// `aplicarEstado()` a restaura: configurações salvas, predefinições e desfazer/refazer
// usam as duas. `sincronizar()` deixa a tela coerente com o estado atual.
const SEGS = {
  formato: 'seg-formato', escala: 'seg-escala', metodo: 'seg-metodo', prop: 'seg-prop', propModo: 'seg-prop-modo',
  redim: 'seg-redim', bordaLados: 'seg-borda-lados', marca: 'seg-marca', marcaPos: 'marca-pos',
};
const PALETAS = { fundo: ['swatches', 'cor'], bordaCor: ['swatches-borda', 'cor-borda'], marcaCor: ['swatches-marca', 'cor-marca'] };
const CAMPOS = [
  'qualidade', 'alvo-on', 'alvo', 'largura', 'altura', 'percentual',
  'auto', 'pb', 'brilho', 'contraste', 'saturacao', 'temperatura', 'realce', 'desfoque',
  'nitidez', 'rostos', 'fundo-on', 'borda-on', 'borda', 'meta',
  'marca-texto', 'marca-tam', 'marca-opac', 'nome-prefixo', 'nome-sufixo', 'nome-lote-on', 'nome-lote',
];
const GEOMETRIA = ['rot', 'fh', 'fv'];   // vale só para a sessão: fica fora das configurações salvas e predefinições
const COM_ALVO = ['JPEG', 'WEBP', 'AVIF', 'PNG', 'GIF', 'ORIGINAL'];
const ANIMADOS = ['GIF', 'WEBP', 'PNG', 'ORIGINAL'];
const pct = v => v + '%';
const RANGES = {
  qualidade: v => v, nitidez: pct, percentual: pct, brilho: pct, contraste: pct, saturacao: pct,
  temperatura: v => (v > 0 ? '+' : '') + v, realce: pct, desfoque: v => (+v).toFixed(1),
  borda: pct, 'marca-tam': pct, 'marca-opac': pct,
};
const chk = id => $(id).checked;

function sincronizar() {
  Object.entries(SEGS).forEach(([k, id]) =>
    $(id).querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.v === String(st[k]))));
  Object.entries(PALETAS).forEach(([k, [id, corId]]) => {
    let achou = false;
    $(id).querySelectorAll('button.sw').forEach(b => { const on = b.dataset.v === st[k]; b.classList.toggle('on', on); achou ||= on; });
    const pick = $(corId).parentElement;
    pick.classList.toggle('on', !achou);
    if (!achou && /^#[0-9a-f]{6}$/i.test(st[k])) { $(corId).value = st[k]; pick.style.background = st[k]; }
  });
  Object.entries(RANGES).forEach(([id, fmt]) => {
    const el = $(id);
    el.style.setProperty('--p', ((el.value - el.min) / (el.max - el.min) * 100) + '%');
    if ($(id + '-out')) $(id + '-out').textContent = fmt(el.value);
  });
  const completar = st.prop && st.propModo === 'completar';
  $('qualidade-wrap').hidden = !LOSSY.includes(st.formato);
  $('alvo-wrap').hidden = !COM_ALVO.includes(st.formato);
  $('alvo').disabled = !chk('alvo-on');
  $('upscale-sub').classList.toggle('off', st.escala === 1);
  $('redim-px').hidden = $('redim-hint').hidden = st.redim !== 'px';
  $('redim-pct').hidden = st.redim !== 'pct';
  $('seg-prop-modo').hidden = !st.prop;
  $('n-prop').innerHTML = t(completar ? 'tam.completar.hint' : 'tam.crop.hint');
  $('fundo-sub').classList.toggle('off', !chk('fundo-on'));
  $('borda-sub').classList.toggle('off', !chk('borda-on'));
  $('borda-cor-wrap').classList.toggle('off', !chk('borda-on') && !completar);
  $('marca-sub').hidden = !st.marca;
  $('marca-texto-wrap').hidden = $('swatches-marca').hidden = st.marca !== 'texto';
  $('marca-logo-wrap').hidden = st.marca !== 'logo';
  const lote = chk('nome-lote-on');
  $('nome-lote').disabled = !lote;
  $('nome-prefixo').disabled = $('nome-sufixo').disabled = lote;
  $('flip-h').classList.toggle('on', st.fh);
  $('flip-v').classList.toggle('on', st.fv);
  notaMetodo();
}

// --- eventos: cada controle só muda o estado e pede para atualizar
Object.entries(SEGS).forEach(([k, id]) => $(id).querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
  if (b.disabled) return;
  st[k] = k === 'escala' ? +b.dataset.v : b.dataset.v;
  atualizar();
  if ((k === 'prop' || k === 'propModo') && corteAtivo) iniciarCorte();
})));
Object.entries(PALETAS).forEach(([k, [id, corId]]) => {
  $(id).querySelectorAll('button.sw').forEach(b => b.addEventListener('click', () => { st[k] = b.dataset.v; atualizar(); }));
  $(corId).addEventListener('input', () => { st[k] = $(corId).value; atualizar(); });
});
CAMPOS.forEach(id => $(id).addEventListener($(id).type === 'checkbox' ? 'change' : 'input', atualizar));

// girar/espelhar não estraga o corte: ele é guardado em coordenadas da imagem original
function geometria(fn) { return () => { fn(); if (corteAtivo) iniciarCorte(); atualizar(); }; }
$('rot-l').addEventListener('click', geometria(() => { st.rot = (st.rot + 270) % 360; }));
$('rot-r').addEventListener('click', geometria(() => { st.rot = (st.rot + 90) % 360; }));
$('flip-h').addEventListener('click', geometria(() => { st.fh = !st.fh; }));
$('flip-v').addEventListener('click', geometria(() => { st.fv = !st.fv; }));
$('reset-aj').addEventListener('click', geometria(() => {
  st.rot = 0; st.fh = st.fv = false;
  ['brilho', 'contraste', 'saturacao'].forEach(id => $(id).value = 100);
  ['temperatura', 'realce', 'desfoque'].forEach(id => $(id).value = 0);
  $('auto').checked = $('pb').checked = false;
}));

// --- logo da marca d'água: fica na memória e, se for pequeno, também salvo no navegador
let marcaLogo = null;   // { file, img }
const CHAVE_LOGO = 'revela-marca-logo';
function carregarLogo(file, salvar = true) {
  const img = new Image();
  img.onload = () => {
    marcaLogo = { file, img };
    $('marca-logo-nome').textContent = file.name;
    $('marca-logo-nome').removeAttribute('data-i18n');
    atualizar();
  };
  img.onerror = () => toast(t('drop.none'), true);
  img.src = URL.createObjectURL(file);
  if (!salvar) return;
  try { localStorage.removeItem(CHAVE_LOGO); } catch {}
  if (file.size > 1.5e6) return;
  const leitor = new FileReader();
  leitor.onload = () => { try { localStorage.setItem(CHAVE_LOGO, JSON.stringify({ nome: file.name, url: leitor.result })); } catch {} };
  leitor.readAsDataURL(file);
}
async function restaurarLogo() {
  try {
    const salvo = JSON.parse(localStorage.getItem(CHAVE_LOGO) || 'null');
    if (!salvo) return;
    const blob = await (await fetch(salvo.url)).blob();
    carregarLogo(new File([blob], salvo.nome, { type: blob.type }), false);
  } catch {}
}
$('marca-logo-btn').addEventListener('click', () => $('marca-logo-input').click());
$('marca-logo-input').addEventListener('change', e => { if (e.target.files[0]) carregarLogo(e.target.files[0]); e.target.value = ''; });

// --- nome dos arquivos de saída
const limparNome = s => s.replace(/[\\/:*?"<>|\u0000-\u001f]+/g, '').trim();
function nomeFinal(it) {
  if (chk('nome-lote-on')) {
    const digitos = Math.max(2, String(itens.length).length);
    return `${limparNome($('nome-lote').value) || 'imagem'}_${String(itens.indexOf(it) + 1).padStart(digitos, '0')}`;
  }
  return limparNome($('nome-prefixo').value + it.nome + $('nome-sufixo').value) || 'imagem';
}

function opcoes() {
  const texto = $('marca-texto').value.trim();
  const marca = st.marca === 'texto' && !texto ? '' : st.marca;
  return {
    formato: st.formato,
    qualidade: $('qualidade').value,
    alvo_kb: chk('alvo-on') && COM_ALVO.includes(st.formato) ? Math.max(5, +$('alvo').value || 0) : 0,
    remover_metadados: chk('meta') ? 1 : 0,
    rotacao: st.rot, espelhar_h: st.fh ? 1 : 0, espelhar_v: st.fv ? 1 : 0,
    proporcao: st.prop, proporcao_modo: st.propModo,
    redim_modo: st.redim, largura: +$('largura').value || 0, altura: +$('altura').value || 0, percentual: $('percentual').value,
    auto_ajuste: chk('auto') ? 1 : 0, pb: chk('pb') ? 1 : 0,
    brilho: $('brilho').value / 100, contraste: $('contraste').value / 100, saturacao: $('saturacao').value / 100,
    temperatura: +$('temperatura').value, realce: $('realce').value / 100, desfoque: +$('desfoque').value,
    escala: st.escala, metodo: st.metodo, nitidez: $('nitidez').value / 100,
    rostos: chk('rostos') ? 1 : 0,
    remover_fundo: chk('fundo-on') ? 1 : 0, fundo: st.fundo,
    borda: chk('borda-on') ? +$('borda').value : 0, borda_lados: st.bordaLados, borda_cor: st.bordaCor,
    marca, marca_texto: texto, marca_tam: +$('marca-tam').value, marca_opacidade: +$('marca-opac').value,
    marca_pos: st.marcaPos, marca_cor: st.marcaCor,
  };
}
const usaIA = o => o.escala > 1 || o.rostos || o.remover_fundo;
// margens da borda em pixels (mesma conta do servidor: % do maior lado)
function margensBorda(w, h, o) {
  if (!o.borda) return [0, 0];
  const m = Math.round(Math.max(w, h) * o.borda / 100);
  return [o.borda_lados === 'vertical' ? 0 : m, o.borda_lados === 'laterais' ? 0 : m];
}
// faixas para completar a proporção sem cortar: [esquerda, topo, direita, base]
function preenchimento(W, H, o) {
  if (!o.proporcao || o.proporcao_modo !== 'completar') return [0, 0, 0, 0];
  const r = PROP[o.proporcao];
  if (W / H > r) { const e = Math.max(0, Math.round(W / r) - H); return [0, Math.floor(e / 2), 0, e - Math.floor(e / 2)]; }
  const e = Math.max(0, Math.round(H * r) - W);
  return [Math.floor(e / 2), 0, e - Math.floor(e / 2), 0];
}
// proporção que trava o corte (no modo "completar" o corte é livre)
const travaCorte = o => o.proporcao && o.proporcao_modo === 'cortar' ? PROP[o.proporcao] : 0;

// ================= estado: salvar, predefinições, desfazer =================
function estado(comGeometria = true) {
  const s = { ...st };
  if (!comGeometria) GEOMETRIA.forEach(k => delete s[k]);
  const campos = {};
  CAMPOS.forEach(id => { const el = $(id); campos[id] = el.type === 'checkbox' ? el.checked : el.value; });
  return { st: s, campos };
}
function aplicarEstado(e, { silencioso = false } = {}) {
  Object.entries(e.st || {}).forEach(([k, v]) => { if (k in st) st[k] = v; });
  Object.entries(e.campos || {}).forEach(([id, v]) => {
    const el = $(id);
    if (!el) return;
    if (el.type === 'checkbox') el.checked = !!v; else el.value = v;
  });
  if (!metodoOk[st.metodo]) st.metodo = ['realesrgan', 'fsrcnn', 'classico'].find(m => metodoOk[m]);
  if (!STATUS.rostos.disponivel) $('rostos').checked = false;
  if (!STATUS.fundo.disponivel) $('fundo-on').checked = false;
  if (silencioso) return;
  atualizar();
  if (corteAtivo) iniciarCorte();
}

const CHAVE_CONFIG = 'revela-config-v1';
const CHAVE_PRESETS = 'revela-presets-v1';
let PADRAO = null;          // estado inicial da página: base das predefinições e do "padrão"
let salvarT = null;
function salvarConfig() {
  if (!PADRAO) return;
  clearTimeout(salvarT);
  salvarT = setTimeout(() => { try { localStorage.setItem(CHAVE_CONFIG, JSON.stringify(estado(false))); } catch {} }, 300);
}

// predefinições prontas: só o que muda em relação ao padrão
const PRESETS = [
  { id: 'perfil', st: { formato: 'JPEG', prop: '1:1', propModo: 'cortar', redim: 'px' }, campos: { largura: 800, altura: 800 } },
  { id: 'story', st: { formato: 'JPEG', prop: '9:16', propModo: 'completar', bordaCor: 'auto', redim: 'px' }, campos: { largura: 1080, altura: 1920 } },
  { id: 'whatsapp', st: { formato: 'JPEG', redim: 'px' }, campos: { largura: 1600, 'alvo-on': true, alvo: 300 } },
  { id: 'web', st: { formato: 'WEBP', redim: 'px' }, campos: { largura: 1920, qualidade: 82 } },
  { id: 'loja', st: { formato: 'JPEG', prop: '1:1', propModo: 'completar', fundo: '#ffffff', bordaCor: '#ffffff', redim: 'px' },
    campos: { 'fundo-on': true, 'borda-on': true, borda: 6, largura: 1200, altura: 1200 } },
  { id: 'icone', st: { formato: 'ICO', prop: '1:1', propModo: 'completar', bordaCor: '' } },
];
const copia = o => JSON.parse(JSON.stringify(o));
function meusPresets() { try { return JSON.parse(localStorage.getItem(CHAVE_PRESETS) || '[]'); } catch { return []; } }
function guardarPresets(lista) { try { localStorage.setItem(CHAVE_PRESETS, JSON.stringify(lista)); } catch {} }

// marca d'água, nomes e privacidade são escolhas da pessoa: as predefinições prontas não mexem
const PESSOAIS = { st: ['marca', 'marcaPos', 'marcaCor'],
  campos: ['marca-texto', 'marca-tam', 'marca-opac', 'nome-prefixo', 'nome-sufixo', 'nome-lote-on', 'nome-lote', 'meta'] };
function usarPreset(p, nome, { tudo = false } = {}) {
  const e = copia(PADRAO);
  if (!tudo) {
    const atual = estado(false);
    PESSOAIS.st.forEach(k => { e.st[k] = atual.st[k]; });
    PESSOAIS.campos.forEach(k => { e.campos[k] = atual.campos[k]; });
  }
  Object.assign(e.st, p.st || {});
  Object.assign(e.campos, p.campos || {});
  aplicarEstado(e);
  toast(t('preset.aplicado', { p: nome }));
}
let salvandoPreset = false;
function renderPresets() {
  const lista = $('presets-list');
  lista.innerHTML = '';
  const chip = (texto, titulo, fn, cls = '') => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'pchip ' + cls; b.textContent = texto; if (titulo) b.title = titulo;
    b.addEventListener('click', fn);
    lista.appendChild(b);
    return b;
  };
  chip('↺ ' + t('preset.padrao'), t('preset.padrao.d'), () => usarPreset({}, t('preset.padrao'), { tudo: true }), 'reset');
  PRESETS.forEach(p => chip(t('preset.' + p.id), t('preset.' + p.id + '.d'), () => usarPreset(p, t('preset.' + p.id))));
  meusPresets().forEach((p, i) => {
    const b = chip(p.nome, '', () => { aplicarEstado(copia(p.e)); toast(t('preset.aplicado', { p: p.nome })); }, 'meu');
    const x = document.createElement('span');
    x.className = 'x'; x.textContent = '×'; x.title = t('preset.apagar', { p: p.nome });
    x.addEventListener('click', ev => {
      ev.stopPropagation();
      const l = meusPresets(); l.splice(i, 1); guardarPresets(l); renderPresets();
    });
    b.appendChild(x);
  });
  if (salvandoPreset) {
    const inp = document.createElement('input');
    inp.className = 'pchip-inp'; inp.maxLength = 30; inp.placeholder = t('preset.nome');
    inp.setAttribute('aria-label', t('preset.nome'));
    const fim = ok => {
      if (!salvandoPreset) return;
      salvandoPreset = false;
      const nome = inp.value.trim();
      if (ok && nome) {
        const l = meusPresets().filter(p => p.nome !== nome);
        l.push({ nome, e: estado(false) }); guardarPresets(l);
        toast(t('preset.salvo', { p: nome }));
      }
      renderPresets();
    };
    inp.addEventListener('keydown', ev => { if (ev.key === 'Enter') fim(true); if (ev.key === 'Escape') fim(false); ev.stopPropagation(); });
    inp.addEventListener('blur', () => fim(true));
    lista.appendChild(inp);
    inp.focus();
  } else {
    chip('+ ' + t('preset.salvar'), t('preset.salvar.d'), () => { salvandoPreset = true; renderPresets(); }, 'add');
  }
}

// desfazer/refazer: fotos do estado (com giro, espelho e cortes de cada imagem)
const hist = { pilha: [], pos: -1, ultimo: '', aplicando: false, t: null };
function fotoHistorico() {
  const e = estado(true);
  e.cortes = {};
  itens.forEach(i => { if (i.corte) e.cortes[i.id] = { ...i.corte }; });
  return JSON.stringify(e);
}
function gravarHistorico() {
  clearTimeout(hist.t); hist.t = null;
  const f = fotoHistorico();
  if (f === hist.ultimo) return;
  hist.pilha = hist.pilha.slice(0, hist.pos + 1);
  hist.pilha.push(f);
  if (hist.pilha.length > 100) hist.pilha.shift();
  hist.pos = hist.pilha.length - 1; hist.ultimo = f;
  botoesHistorico();
}
function registrarHistorico() {
  if (hist.aplicando || !PADRAO) return;
  clearTimeout(hist.t);
  hist.t = setTimeout(gravarHistorico, 400);
}
function irHistorico(d) {
  if (rodando) return;
  if (hist.t) gravarHistorico();
  const p = hist.pos + d;
  if (p < 0 || p >= hist.pilha.length) return;
  hist.pos = p; hist.ultimo = hist.pilha[p];
  const e = JSON.parse(hist.pilha[p]);
  hist.aplicando = true;
  itens.forEach(i => { i.corte = e.cortes[i.id] ? { ...e.cortes[i.id] } : null; });
  aplicarEstado(e);
  hist.aplicando = false;
  botoesHistorico();
}
function botoesHistorico() {
  $('desfazer').disabled = hist.pos <= 0;
  $('refazer').disabled = hist.pos >= hist.pilha.length - 1;
}
$('desfazer').addEventListener('click', () => irHistorico(-1));
$('refazer').addEventListener('click', () => irHistorico(1));

// ================= geometria do corte =================
// O corte é guardado em frações (0–1) da imagem ORIGINAL; a tela mostra a imagem já
// girada/espelhada. Estas funções convertem entre os dois espaços.
function girarPonto([x, y], rot) {
  if (rot === 90) return [1 - y, x];
  if (rot === 180) return [1 - x, 1 - y];
  if (rot === 270) return [y, 1 - x];
  return [x, y];
}
function retangulo(a, b) {
  return { x: Math.min(a[0], b[0]), y: Math.min(a[1], b[1]), w: Math.abs(a[0] - b[0]), h: Math.abs(a[1] - b[1]) };
}
function paraTela(r, o) {
  const f = p => { let [x, y] = girarPonto(p, o.rotacao); if (o.espelhar_h) x = 1 - x; if (o.espelhar_v) y = 1 - y; return [x, y]; };
  return retangulo(f([r.x, r.y]), f([r.x + r.w, r.y + r.h]));
}
function paraOriginal(r, o) {
  const f = ([x, y]) => { if (o.espelhar_h) x = 1 - x; if (o.espelhar_v) y = 1 - y; return girarPonto([x, y], (360 - o.rotacao) % 360); };
  return retangulo(f([r.x, r.y]), f([r.x + r.w, r.y + r.h]));
}
const textoCorte = c => c ? [c.x, c.y, c.w, c.h].map(v => Math.min(1, Math.max(0, v)).toFixed(5)).join(',') : '';

// dimensões previstas da saída (mesma lógica do servidor)
function prever(it, o) {
  let w = it.w, h = it.h;
  if (!w) return null;
  if (it.corte) { w = Math.max(1, Math.round(it.corte.w * w)); h = Math.max(1, Math.round(it.corte.h * h)); }
  if (o.rotacao % 180) [w, h] = [h, w];
  const r = it.corte ? 0 : travaCorte(o);
  if (r) { if (w / h > r) w = Math.round(h * r); else h = Math.round(w / r); }
  w *= o.escala; h *= o.escala;
  const [mx, my] = margensBorda(w, h, o);
  w += 2 * mx; h += 2 * my;
  const [pl, pt, pr, pb] = preenchimento(w, h, o);
  w += pl + pr; h += pt + pb;
  if (o.redim_modo === 'pct') { w = Math.round(w * o.percentual / 100); h = Math.round(h * o.percentual / 100); }
  else if (o.redim_modo === 'px' && (o.largura || o.altura)) {
    const f = o.largura && o.altura ? Math.min(o.largura / w, o.altura / h) : o.largura ? o.largura / w : o.altura / h;
    w = Math.round(w * f); h = Math.round(h * f);
  }
  return [Math.max(1, w), Math.max(1, h)];
}

function atualizar() {
  sincronizar();
  const o = opcoes();
  // resumos nas seções
  const fmtNome = { JPEG: 'JPG', ORIGINAL: t('sum.original') }[o.formato] || o.formato;
  $('v-saida').textContent = fmtNome + (LOSSY.includes(o.formato) ? ' · q' + o.qualidade : '') + (o.alvo_kb ? ` · ≤${o.alvo_kb} KB` : '');
  const ia = [];
  if (o.escala > 1) ia.push(`${o.escala}× ${METODO_NOME[o.metodo]}`);
  if (o.rostos) ia.push(t('sum.rostos'));
  if (o.remover_fundo) ia.push(t('sum.semfundo'));
  $('v-ia').textContent = ia.join(' · ') || t('sum.nenhuma');
  const tam = [];
  if (itens.some(i => i.corte)) tam.push(t('sum.corte'));
  if (o.proporcao) tam.push(o.proporcao + (o.proporcao_modo === 'completar' ? ' ' + t('sum.completa') : ''));
  if (o.redim_modo === 'pct') tam.push(o.percentual + '%');
  if (o.redim_modo === 'px' && (o.largura || o.altura)) tam.push(`${o.largura || 'auto'}×${o.altura || 'auto'}`);
  $('v-tam').textContent = tam.join(' · ') || t('sum.original');
  const aj = [];
  if (o.rotacao) aj.push(o.rotacao + '°');
  if (o.espelhar_h || o.espelhar_v) aj.push(t('sum.espelhado'));
  if (o.auto_ajuste) aj.push(t('sum.auto'));
  if (o.pb) aj.push(t('sum.pb'));
  if (o.brilho != 1 || o.contraste != 1 || o.saturacao != 1 || o.temperatura) aj.push(t('sum.cor'));
  if (o.realce || o.desfoque) aj.push(t('sum.foco'));
  $('v-aj').textContent = aj.join(' · ') || t('sum.nenhum');
  $('n-borda').hidden = !(!o.borda_cor && (o.borda || o.proporcao_modo === 'completar') && ['JPEG', 'BMP', 'PDF'].includes(o.formato));
  $('v-borda').textContent = o.borda ? t('sum.borda', { p: o.borda }) : t('sum.nenhuma');
  const marca = o.marca === 'texto' ? `“${o.marca_texto.slice(0, 14)}”` : o.marca === 'logo' ? t('marca.logo') : '';
  $('v-marca').textContent = marca || t('sum.nenhuma');
  $('v-priv').textContent = o.remover_metadados ? t('sum.semexif') : t('sum.comexif');
  $('n-anim').hidden = !(itens.some(i => /gif$/i.test(i.file.type)) && !ANIMADOS.includes(o.formato));

  const chips = [[fmtNome, false], ...ia.map(x => [x, true]), ...tam.map(x => [x, false]), ...aj.map(x => [x, false])];
  if (o.borda) chips.push([t('sum.borda', { p: o.borda }), false]);
  if (marca) chips.push([t('sum.marca'), false]);
  if (o.alvo_kb) chips.push([`≤ ${o.alvo_kb} KB`, false]);
  if (o.remover_metadados) chips.push([t('sum.semexif'), false]);
  $('resume').innerHTML = chips.map(([x, h]) => `<span class="${h ? 'hot' : ''}">${esc(x)}</span>`).join('');

  itens.forEach(it => {
    const el = document.querySelector(`.file[data-id="${it.id}"]`);
    if (!el) return;
    const p = prever(it, o);
    const mudou = p && (p[0] !== it.w || p[1] !== it.h);
    el.querySelector('.dims').innerHTML = it.w ? `${it.w}×${it.h}` + (mudou ? ` <span class="arrow">→ ${p[0]}×${p[1]}</span>` : '')
      + (it.corte ? ` <span class="cut">✂ ${esc(t('list.cropped'))}</span>` : '') : '…';
    const final = nomeFinal(it);
    el.querySelector('.ren').textContent = final !== it.nome ? '→ ' + final : '';
  });
  desenharPrevia();
  validar();
  salvarConfig();
  registrarHistorico();
}

// ================= arquivos =================
const drop = $('dropzone'), input = $('file-input');
drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); add(e.dataTransfer.files); });
input.addEventListener('change', () => { add(input.files); input.value = ''; });
document.addEventListener('paste', e => {
  const files = [...(e.clipboardData?.items || [])].filter(i => i.type.startsWith('image/')).map(i => i.getAsFile());
  if (files.length) add(files);
});
$('clear').addEventListener('click', () => {
  if (rodando) return;
  sairCorte();
  itens.forEach(liberar); itens = []; selId = null; pdfResult = null; $('result').hidden = true; render();
});

const EXT_EXTRA = /\.(heic|heif|avif|tiff?)$/i;
function liberar(it) {
  URL.revokeObjectURL(it.url);
  if (it.preview !== it.url) URL.revokeObjectURL(it.preview);
  if (it.result) URL.revokeObjectURL(it.result.url);
}

function add(list) {
  const novos = [...list].filter(f => f.type.startsWith('image/') || EXT_EXTRA.test(f.name));
  if (!novos.length) return toast(t('drop.none'), true);
  novos.forEach(file => {
    const url = URL.createObjectURL(file);
    const it = { id: ++seq, file, url, preview: url, w: 0, h: 0, nome: (file.name || 'imagem').replace(/\.[^.]+$/, '') || 'imagem', status: '', corte: null };
    carregarPrevia(it);
    itens.push(it);
    if (!selId) selId = it.id;
  });
  pdfResult = null;
  render();
}

// o navegador não abre HEIC/TIFF: pede uma miniatura em JPEG para o servidor
function carregarPrevia(it) {
  const img = new Image();
  img.onload = () => { it.w = img.naturalWidth; it.h = img.naturalHeight; it.img = img; render(); };
  img.onerror = async () => {
    try {
      const fd = new FormData(); fd.append('imagem', it.file);
      const r = await fetch('/miniatura', { method: 'POST', body: fd, headers: { 'Accept-Language': LANG } });
      if (!r.ok) throw 0;
      const blob = await r.blob();
      it.preview = URL.createObjectURL(blob);
      const [w, h] = (r.headers.get('X-Dimensoes') || '0x0').split('x').map(Number);
      const im2 = new Image();
      im2.onload = () => { it.img = im2; it.w = w || im2.naturalWidth; it.h = h || im2.naturalHeight; render(); };
      im2.src = it.preview;
    } catch { it.status = 'erro'; it.erro = t('st.unsupported'); render(); }
  };
  img.src = it.url;
}

function render() {
  const list = $('file-list');
  list.innerHTML = '';
  const n = itens.length;
  drop.classList.toggle('compact', n > 0);
  $('drop-title').textContent = n ? t('drop.more') : t('drop.title');
  $('list-head').hidden = !n;
  $('stage').hidden = !n;
  $('count').textContent = t('list.files', { n });

  itens.forEach((it, i) => {
    const el = document.createElement('div');
    el.className = 'file' + (it.id === selId ? ' sel' : '');
    el.dataset.id = it.id;
    el.innerHTML = `
      <img alt="">
      <div class="file-meta">
        <input class="file-name" spellcheck="false">
        <div class="file-info"><span>${kb(it.file.size)}</span><span class="dims"></span><span class="ren"></span></div>
        <div class="prog"><i></i></div>
        <div class="st"></div>
      </div>
      <div class="file-actions"></div>`;
    el.querySelector('img').src = it.preview;
    const nm = el.querySelector('.file-name');
    nm.value = it.nome;
    nm.setAttribute('aria-label', t('list.name'));
    nm.addEventListener('input', () => { it.nome = nm.value; atualizar(); });
    nm.addEventListener('click', e => e.stopPropagation());
    el.addEventListener('click', () => selecionar(it));
    pintarStatus(el, it);

    const acts = el.querySelector('.file-actions');
    if (it.result) {
      const dl = document.createElement('a');
      dl.className = 'ib go-dl'; dl.href = it.result.url; dl.download = it.result.filename; dl.title = t('list.download', { f: it.result.filename });
      dl.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v12M6 10l6 6 6-6M4 20h16"/></svg>';
      dl.addEventListener('click', e => e.stopPropagation());
      acts.appendChild(dl);
    }
    const x = document.createElement('button');
    x.type = 'button'; x.className = 'ib'; x.setAttribute('aria-label', t('list.remove')); x.title = t('list.remove'); x.disabled = rodando;
    x.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>';
    x.addEventListener('click', e => { e.stopPropagation(); remover(it); });
    acts.appendChild(x);
    list.appendChild(el);
  });
  rodape();
  atualizar();
}

function remover(it) {
  if (rodando || !it) return;
  const i = itens.indexOf(it);
  if (i < 0) return;
  if (selId === it.id) sairCorte();
  liberar(it); itens.splice(i, 1);
  if (selId === it.id) selId = (itens[i] || itens[i - 1])?.id ?? null;
  pdfResult = null; render();
}

function selecionar(it) {
  if (corteAtivo && selId !== it.id) sairCorte();
  selId = it.id;
  document.querySelectorAll('.file').forEach(f => f.classList.toggle('sel', +f.dataset.id === selId));
  desenharPrevia();
  if (it.result) mostrarResultado(it);
}

function textoStatus(it) {
  switch (it.status) {
    case 'fila': return it.posicao ? t('st.posicao', { n: it.posicao }) : t('st.fila');
    case 'enviando': return t('st.enviando', { p: Math.round(it.prog || 0) });
    case 'processando': {
      const etapa = it.etapa && t('st.' + it.etapa) !== 'st.' + it.etapa ? t('st.' + it.etapa) : t('st.processando');
      return ['upscale', 'quadros'].includes(it.etapa) && it.prog ? `${etapa} ${Math.round(it.prog)}%` : etapa;
    }
    case 'baixando': return t('st.baixando');
    case 'pronto': return it.result ? `✓ ${it.result.filename} · ${kb(it.result.blob.size)}` : '✓';
    case 'cancelado': return '— ' + t('st.cancelado');
    case 'erro': return '✕ ' + (it.erro || t('st.erro'));
    default: return '';
  }
}
function pintarStatus(el, it) {
  el.dataset.st = it.status;
  // barra: upload e upscale têm progresso real; outras etapas ficam "listradas"
  const determinado = it.status === 'enviando' || (it.status === 'processando' && ['upscale', 'quadros'].includes(it.etapa) && it.prog > 0);
  el.classList.toggle('det', determinado);
  el.querySelector('.prog i').style.width = (determinado ? it.prog || 0 : 0) + '%';
  el.querySelector('.st').textContent = textoStatus(it);
}
function atualizarItem(it) {
  const el = document.querySelector(`.file[data-id="${it.id}"]`);
  if (el) pintarStatus(el, it);
}

function rodape() {
  const prontos = itens.filter(i => i.result);
  const erros = itens.filter(i => i.status === 'erro').length;
  $('list-foot').hidden = !(pdfResult || prontos.length > 1);
  if (pdfResult) {
    $('sum').textContent = t('list.pdf', { n: itens.length, s: kb(pdfResult.blob.size) });
    $('zip-label').textContent = t('list.download', { f: pdfResult.filename });
  } else if (prontos.length > 1) {
    const total = prontos.reduce((s, i) => s + i.result.blob.size, 0);
    $('sum').textContent = t('list.ready', { n: prontos.length, s: kb(total) }) + (erros ? t('list.errors', { n: erros }) : '');
    $('zip-label').textContent = t('list.zip');
  }
}

function validar() {
  const nomes = itens.map(it => nomeFinal(it).toLowerCase());
  let ok = true;
  itens.forEach((it, i) => {
    const dup = nomes.indexOf(nomes[i]) !== i || nomes.lastIndexOf(nomes[i]) !== i;
    const inp = document.querySelector(`.file[data-id="${it.id}"] .file-name`);
    if (inp) inp.classList.toggle('dup', dup);
    if (dup) ok = false;
  });
  const o = opcoes();
  const n = itens.length;
  const pxInvalido = o.redim_modo === 'px' && !o.largura && !o.altura;
  const semLogo = o.marca === 'logo' && !marcaLogo;
  if (rodando) { botaoRodando(); return ok; }
  $('go').classList.remove('cancel');
  $('go').disabled = !n || !ok || pxInvalido || semLogo;
  $('go-label').textContent = !n ? t('go.add')
    : !ok ? t('go.dup')
    : pxInvalido ? t('go.px')
    : semLogo ? t('go.logo')
    : o.formato === 'PDF' ? t('go.pdf', { n })
    : t(usaIA(o) ? 'go.process' : 'go.convert', { n });
  return ok;
}

// durante o processamento o botão principal vira "Cancelar"
function botaoRodando() {
  $('go').disabled = cancelando;
  $('go').classList.add('cancel');
  if (cancelando) { $('go-label').textContent = t('go.canceling'); return; }
  if (pdfResult === 'gerando') { $('go-label').textContent = t('go.pdfing'); return; }
  const feitos = itens.filter(i => ['pronto', 'erro', 'cancelado'].includes(i.status)).length;
  $('go-label').textContent = t('go.running', { f: feitos, n: itens.length });
}

// ================= prévia ao vivo (canvas) =================
const cv = $('preview');
let corteAtivo = false;
let corteTela = null;   // retângulo em frações da imagem como aparece na tela

function desenharPrevia() {
  const it = itens.find(i => i.id === selId);
  $('tools-view').hidden = !it || !it.img || corteAtivo || rodando;
  if (!it || !it.img) { cv.width = cv.height = 0; $('stage-tags').innerHTML = ''; return; }
  const o = opcoes();
  const img = it.img;
  const MAX = 900;
  const f = Math.min(1, MAX / Math.max(img.naturalWidth, img.naturalHeight));
  const w = Math.round(img.naturalWidth * f), h = Math.round(img.naturalHeight * f);
  const rot = o.rotacao % 180 !== 0;
  const cw = rot ? h : w, ch = rot ? w : h;
  // área visível: tudo (editando o corte), o corte manual, ou o corte centralizado da proporção
  let cx = 0, cy = 0, ow = cw, oh = ch;
  const trava = travaCorte(o);
  if (!corteAtivo && it.corte) {
    const r = paraTela(it.corte, o);
    cx = r.x * cw; cy = r.y * ch; ow = Math.max(1, Math.round(r.w * cw)); oh = Math.max(1, Math.round(r.h * ch));
  } else if (!corteAtivo && trava) {
    if (cw / ch > trava) { ow = Math.round(ch * trava); cx = (cw - ow) / 2; } else { oh = Math.round(cw / trava); cy = (ch - oh) / 2; }
  }
  // borda e preenchimento da proporção (não aparecem enquanto o corte está sendo editado)
  const [mx, my] = corteAtivo ? [0, 0] : margensBorda(ow, oh, o);
  const W = ow + 2 * mx, H = oh + 2 * my;
  const [pl, pt, pr, pb] = corteAtivo ? [0, 0, 0, 0] : preenchimento(W, H, o);
  const x0 = pl + mx, y0 = pt + my;
  cv.width = W + pl + pr; cv.height = H + pt + pb;
  const ctx = cv.getContext('2d', { willReadFrequently: true });
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.save();
  ctx.beginPath(); ctx.rect(x0, y0, ow, oh); ctx.clip();
  ctx.translate(x0, y0);
  ctx.filter = filtroPrevia(it, o, ow, oh);
  ctx.translate(-cx, -cy);
  ctx.translate(cw / 2, ch / 2);
  ctx.scale(o.espelhar_h ? -1 : 1, o.espelhar_v ? -1 : 1);
  ctx.rotate(o.rotacao * Math.PI / 180);
  ctx.drawImage(img, -w / 2, -h / 2, w, h);
  ctx.restore();

  const borda = mx || my, preenche = pl || pt || pr || pb;
  if (borda || preenche) {
    // a IA não roda na prévia: com remoção de fundo, a cor automática é a cor de fundo escolhida
    const corDe = lados => o.borda_cor !== 'auto' ? o.borda_cor : o.remover_fundo ? o.fundo : corDaBeirada(ctx, x0, y0, ow, oh, lados);
    const corB = borda ? corDe(o.borda_lados) : null;
    const ladosP = pl || pr ? 'laterais' : 'vertical';
    const coberto = (ladosP === 'laterais' && mx) || (ladosP === 'vertical' && my);
    const corP = preenche ? (coberto ? corB : corDe(ladosP)) : null;
    mostrarCorAuto(o.borda_cor === 'auto' ? (borda ? corB : corP) : null);
    // só as molduras: pixels transparentes da própria imagem continuam transparentes
    pintarEmVolta(ctx, [0, 0, cv.width, cv.height], [pl, pt, W, H], corP);
    pintarEmVolta(ctx, [pl, pt, W, H], [x0, y0, ow, oh], corB);
  }
  if (!corteAtivo && o.marca) desenharMarca(ctx, cv.width, cv.height, o);

  if (corteAtivo) { $('stage-tags').innerHTML = ''; desenharCorte(); return; }
  const tags = [`<span class="tagimg">${esc(t('prev.live'))}</span>`];
  const p = prever(it, o);
  if (p) tags.push(`<span class="tagimg">${p[0]}×${p[1]}</span>`);
  if (usaIA(o)) tags.push(`<span class="tagimg hot">${esc(t('prev.ia'))}</span>`);
  $('stage-tags').innerHTML = tags.join('');
}

// pinta a área entre o retângulo de fora e o de dentro
function pintarEmVolta(ctx, [X, Y, W, H], [x, y, w, h], cor) {
  if (!cor || (X === x && Y === y && W === w && H === h)) return;
  ctx.fillStyle = cor;
  ctx.fillRect(X, Y, W, y - Y); ctx.fillRect(X, y + h, W, Y + H - y - h);
  ctx.fillRect(X, y, x - X, h); ctx.fillRect(x + w, y, X + W - x - w, h);
}

// ---- filtros da prévia: mesma ordem dos ajustes no servidor
// (temperatura, nitidez e auto-ajuste não existem em CSS: viram filtros SVG)
const NS_SVG = 'http://www.w3.org/2000/svg';
function filtroSvg(id, montar) {
  if (!document.getElementById(id)) {
    const svg = $('fx');
    while (svg.children.length > 24) svg.firstElementChild.remove();
    const f = document.createElementNS(NS_SVG, 'filter');
    f.id = id;
    f.setAttribute('color-interpolation-filters', 'sRGB');
    montar(f);
    svg.appendChild(f);
  }
  return `url(#${id})`;
}
const elSvg = (pai, nome, attrs) => {
  const el = document.createElementNS(NS_SVG, nome);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
  pai.appendChild(el);
  return el;
};
// níveis do auto-ajuste (autocontraste por canal, cortando 0,5% de cada ponta, como o Pillow)
function niveisAuto(it) {
  if (it.niveis) return it.niveis;
  const c = document.createElement('canvas');
  const k = Math.min(1, 256 / Math.max(it.img.naturalWidth, it.img.naturalHeight));
  c.width = Math.max(1, Math.round(it.img.naturalWidth * k)); c.height = Math.max(1, Math.round(it.img.naturalHeight * k));
  const x = c.getContext('2d', { willReadFrequently: true });
  x.drawImage(it.img, 0, 0, c.width, c.height);
  const d = x.getImageData(0, 0, c.width, c.height).data;
  const hist = [0, 1, 2].map(() => new Uint32Array(256));
  for (let i = 0; i < d.length; i += 4) for (let ch = 0; ch < 3; ch++) hist[ch][d[i + ch]]++;
  const corte = d.length / 4 * 0.005;
  it.niveis = hist.map(hh => {
    let lo = 0, hi = 255, s = 0;
    for (; lo < 255; lo++) { s += hh[lo]; if (s > corte) break; }
    s = 0;
    for (; hi > 0; hi--) { s += hh[hi]; if (s > corte) break; }
    return hi > lo ? [lo, hi] : [0, 255];
  });
  return it.niveis;
}
function filtroPrevia(it, o, ow, oh) {
  const f = [];
  if (o.auto_ajuste) {
    const n = niveisAuto(it);
    f.push(filtroSvg('fxa-' + it.id, el => {
      const ct = elSvg(el, 'feComponentTransfer', {});
      ['R', 'G', 'B'].forEach((c, i) => {
        const [lo, hi] = n[i];
        elSvg(ct, 'feFunc' + c, { type: 'linear', slope: 255 / (hi - lo), intercept: -lo / (hi - lo) });
      });
    }));
  }
  f.push(`brightness(${o.brilho}) contrast(${o.contraste}) saturate(${o.saturacao})`);
  if (o.pb) f.push('grayscale(1)');
  if (o.temperatura || o.realce) {
    const k = o.temperatura / 100 * 0.2, a = o.realce * 0.6;
    f.push(filtroSvg(`fxc-${o.temperatura}-${Math.round(o.realce * 100)}`, el => {
      if (k) elSvg(el, 'feColorMatrix', { type: 'matrix', values: `${1 + k} 0 0 0 0 0 1 0 0 0 0 0 ${1 - k} 0 0 0 0 0 1 0` });
      if (a) elSvg(el, 'feConvolveMatrix', { order: 3, preserveAlpha: 'true', edgeMode: 'duplicate',
        kernelMatrix: `0 ${-a} 0 ${-a} ${1 + 4 * a} ${-a} 0 ${-a} 0` });
    }));
  }
  if (o.desfoque) f.push(`blur(${(o.desfoque / 1000 * Math.max(ow, oh)).toFixed(2)}px)`);
  return f.join(' ');
}

// ---- marca d'água na prévia (mesmo tamanho, posição e mosaico do servidor)
function posicoesMarca(pos, w, h, mw, mh) {
  const margem = Math.round(Math.min(w, h) * 0.03);
  if (pos === 'mosaico') {
    const px = Math.max(1, Math.round(mw * 1.6)), py = Math.max(1, Math.round(mh * 2.6));
    const out = [];
    for (let y = -mh, i = 0; y < h + mh; y += py, i++) {
      const d = Math.floor(px / 2) * (i % 2);
      for (let x = -mw; x < w + mw; x += px) out.push([x + d, y]);
    }
    return out;
  }
  const col = ['tl', 'l', 'bl'].includes(pos) ? 'l' : ['tr', 'r', 'br'].includes(pos) ? 'r' : 'c';
  const lin = ['tl', 't', 'tr'].includes(pos) ? 't' : ['bl', 'b', 'br'].includes(pos) ? 'b' : 'c';
  return [[{ l: margem, c: Math.floor((w - mw) / 2), r: w - mw - margem }[col],
    { t: margem, c: Math.floor((h - mh) / 2), b: h - mh - margem }[lin]]];
}
function desenharMarca(ctx, w, h, o) {
  const alvo = Math.max(4, Math.round(Math.min(w, h) * o.marca_tam / 100));
  let mw, mh, desenhar;
  ctx.save();
  ctx.globalAlpha = o.marca_opacidade / 100;
  if (o.marca === 'texto') {
    ctx.font = `700 ${alvo}px 'Bricolage Grotesque', system-ui, sans-serif`;
    ctx.fillStyle = o.marca_cor;
    ctx.textBaseline = 'alphabetic';
    const m = ctx.measureText(o.marca_texto);
    mw = Math.max(1, Math.round(m.actualBoundingBoxLeft + m.actualBoundingBoxRight));
    mh = Math.max(1, Math.round(m.actualBoundingBoxAscent + m.actualBoundingBoxDescent));
    desenhar = (x, y) => ctx.fillText(o.marca_texto, x + m.actualBoundingBoxLeft, y + m.actualBoundingBoxAscent);
  } else {
    if (!marcaLogo) { ctx.restore(); return; }
    const im = marcaLogo.img;
    mh = alvo; mw = Math.max(1, Math.round(im.naturalWidth * alvo / im.naturalHeight));
    desenhar = (x, y) => ctx.drawImage(im, x, y, mw, mh);
  }
  if (o.marca_pos === 'mosaico') {
    const a = Math.PI / 6;
    const rw = Math.ceil(mw * Math.cos(a) + mh * Math.sin(a)), rh = Math.ceil(mw * Math.sin(a) + mh * Math.cos(a));
    posicoesMarca('mosaico', w, h, rw, rh).forEach(([x, y]) => {
      ctx.save(); ctx.translate(x + rw / 2, y + rh / 2); ctx.rotate(-a); desenhar(-mw / 2, -mh / 2); ctx.restore();
    });
  } else {
    posicoesMarca(o.marca_pos, w, h, mw, mh).forEach(([x, y]) => desenhar(x, y));
  }
  ctx.restore();
}

// cor predominante (mediana) da beirada da imagem nos lados da borda — mesma conta do servidor
function corDaBeirada(ctx, x0, y0, w, h, lados) {
  const t = Math.max(1, Math.round(Math.min(w, h) * 0.02));
  const faixas = [];
  if (lados !== 'vertical') faixas.push([x0, y0, t, h], [x0 + w - t, y0, t, h]);
  if (lados !== 'laterais') faixas.push([x0, y0, w, t], [x0, y0 + h - t, w, t]);
  const hist = [0, 1, 2, 3].map(() => new Uint32Array(256));
  let n = 0;
  for (const f of faixas) {
    const d = ctx.getImageData(...f).data;
    for (let i = 0; i < d.length; i += 4) { for (let c = 0; c < 4; c++) hist[c][d[i + c]]++; n++; }
  }
  const med = hist.map(hh => { let s = 0; for (let v = 0; v < 256; v++) { s += hh[v]; if (s * 2 > n) return v; } return 255; });
  if (med[3] < 128) return '';
  return '#' + med.slice(0, 3).map(v => v.toString(16).padStart(2, '0')).join('');
}
function mostrarCorAuto(cor) {
  const sw = $('sw-auto');
  sw.style.setProperty('--sw-auto', cor || 'var(--paper-2)');
  sw.style.setProperty('--sw-auto-tr', cor === '' ? 'conic-gradient(#ddd 25%, #fff 0 50%, #ddd 0 75%, #fff 0) 0 0 / 10px 10px' : 'none');
}

// ================= corte manual =================
const box = $('crop-box');
const itemSel = () => itens.find(i => i.id === selId);

function dimsTela(it, o) { return o.rotacao % 180 ? [it.h, it.w] : [it.w, it.h]; }

function corteCentral(it, o) {
  const r = travaCorte(o);
  if (!r) return { x: 0, y: 0, w: 1, h: 1 };
  const [W, H] = dimsTela(it, o);
  if (W / H > r) { const w = H * r / W; return { x: (1 - w) / 2, y: 0, w, h: 1 }; }
  const h = W / r / H; return { x: 0, y: (1 - h) / 2, w: 1, h };
}

function iniciarCorte() {
  const it = itemSel();
  if (!it || !it.img || rodando) return;
  const o = opcoes();
  corteAtivo = true;
  // com proporção escolhida, o retângulo atual pode não respeitar a proporção: recomeça centralizado
  const trava = travaCorte(o);
  corteTela = it.corte && !trava ? paraTela(it.corte, o) : corteCentral(it, o);
  if (it.corte && trava) {
    const atual = paraTela(it.corte, o);
    const [W, H] = dimsTela(it, o);
    if (Math.abs(atual.w * W / (atual.h * H) - trava) < 0.01) corteTela = atual;
  }
  $('crop').hidden = false; $('tools-crop').hidden = false; $('stage').classList.add('cropping');
  desenharPrevia();
}
function sairCorte() {
  corteAtivo = false; corteTela = null;
  $('crop').hidden = true; $('tools-crop').hidden = true; $('stage').classList.remove('cropping');
}
function desenharCorte() {
  const r = corteTela;
  Object.assign(box.style, { left: r.x * 100 + '%', top: r.y * 100 + '%', width: r.w * 100 + '%', height: r.h * 100 + '%' });
}
function corteCheio(r) { return r.w > 0.995 && r.h > 0.995; }

$('crop-btn').addEventListener('click', iniciarCorte);
$('crop-cancel').addEventListener('click', () => { sairCorte(); atualizar(); });
$('crop-clear').addEventListener('click', () => { const it = itemSel(); if (it) it.corte = null; sairCorte(); atualizar(); });
$('crop-apply').addEventListener('click', () => {
  const it = itemSel();
  if (it) it.corte = corteCheio(corteTela) ? null : paraOriginal(corteTela, opcoes());
  sairCorte(); atualizar();
});
// mesmo retângulo (em frações) em todas as imagens — útil para lotes de prints ou fotos iguais
$('crop-all').addEventListener('click', () => {
  const c = corteCheio(corteTela) ? null : paraOriginal(corteTela, opcoes());
  itens.forEach(i => { i.corte = c ? { ...c } : null; });
  sairCorte(); atualizar();
  if (c) toast(t('crop.applied_all', { n: itens.length }));
});

(() => {
  const area = $('crop');
  let arrasto = null;
  const MIN = 0.03;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const ponto = e => {
    const r = cv.getBoundingClientRect();
    return [clamp((e.clientX - r.left) / r.width, 0, 1), clamp((e.clientY - r.top) / r.height, 0, 1)];
  };

  area.addEventListener('pointerdown', e => {
    e.preventDefault();
    const p = ponto(e), r = corteTela;
    const h = e.target.dataset.h;
    if (h) {  // canto: o canto oposto fica parado
      arrasto = { tipo: 'redim', ancora: [h.includes('w') ? r.x + r.w : r.x, h.includes('n') ? r.y + r.h : r.y] };
    } else if (e.target === box) {
      arrasto = { tipo: 'mover', inicio: p, orig: { ...r } };
    } else {  // fora do retângulo: desenha um novo
      arrasto = { tipo: 'redim', ancora: p };
      corteTela = { x: p[0], y: p[1], w: 0, h: 0 };
    }
    area.setPointerCapture(e.pointerId);
  });

  area.addEventListener('pointermove', e => {
    if (!arrasto) return;
    const p = ponto(e);
    if (arrasto.tipo === 'mover') {
      const o = arrasto.orig;
      corteTela = { ...o, x: clamp(o.x + p[0] - arrasto.inicio[0], 0, 1 - o.w), y: clamp(o.y + p[1] - arrasto.inicio[1], 0, 1 - o.h) };
    } else {
      const [ax, ay] = arrasto.ancora;
      const dx = p[0] >= ax ? 1 : -1, dy = p[1] >= ay ? 1 : -1;
      let w = Math.abs(p[0] - ax), h = Math.abs(p[1] - ay);
      const prop = travaCorte(opcoes());
      if (prop) {  // trava a proporção (em pixels, não em frações)
        const [W, H] = dimsTela(itemSel(), opcoes());
        if (w * W / (h * H || 1e-9) > prop) w = h * H * prop / W; else h = w * W / prop / H;
        const maxW = dx > 0 ? 1 - ax : ax, maxH = dy > 0 ? 1 - ay : ay;
        const k = Math.min(1, maxW / (w || 1e-9), maxH / (h || 1e-9));
        w *= k; h *= k;
      }
      corteTela = { x: dx > 0 ? ax : ax - w, y: dy > 0 ? ay : ay - h, w, h };
    }
    desenharCorte();
  });

  const soltar = () => {
    if (!arrasto) return;
    arrasto = null;
    // clique sem arrastar: volta para um tamanho utilizável
    if (corteTela.w < MIN || corteTela.h < MIN) corteTela = corteCentral(itemSel(), opcoes());
    desenharCorte();
  };
  area.addEventListener('pointerup', soltar);
  area.addEventListener('pointercancel', soltar);
})();

// ================= atalhos de teclado =================
const ATALHOS = [
  ['Ctrl + Enter', 'kb.go'], ['Ctrl + Z', 'kb.undo'], ['Ctrl + Shift + Z · Ctrl + Y', 'kb.redo'], ['Ctrl + O', 'kb.open'],
  ['Ctrl + V', 'kb.paste'], ['R · Shift + R', 'kb.rot'], ['H · V', 'kb.flip'], ['C', 'kb.crop'],
  ['← →', 'kb.nav'], ['Delete', 'kb.del'], ['Esc · Enter', 'kb.cropkeys'], ['?', 'kb.help'],
];
function abrirAtalhos(abrir = $('atalhos').hidden) {
  $('atalhos-lista').innerHTML = ATALHOS.map(([k, d]) =>
    `<dt>${k.split(' · ').map(x => `<kbd>${esc(x)}</kbd>`).join(' ')}</dt><dd>${esc(t(d))}</dd>`).join('');
  $('atalhos').hidden = !abrir;
  $('atalhos-btn').setAttribute('aria-expanded', String(abrir));
}
$('atalhos-btn').addEventListener('click', e => { e.stopPropagation(); abrirAtalhos(); });
document.addEventListener('click', e => { if (!$('atalhos').hidden && !$('atalhos').contains(e.target)) abrirAtalhos(false); });

const editando = el => el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));
function navegar(d) {
  if (itens.length < 2) return false;
  const i = itens.findIndex(x => x.id === selId);
  selecionar(itens[(i + d + itens.length) % itens.length]);
  document.querySelector('.file.sel')?.scrollIntoView({ block: 'nearest' });
  return true;
}
document.addEventListener('keydown', e => {
  const mod = e.ctrlKey || e.metaKey;
  if (mod && e.key === 'Enter') { e.preventDefault(); if (!$('go').disabled) $('go').click(); return; }
  if (corteAtivo) {
    if (e.key === 'Escape') $('crop-cancel').click();
    if (e.key === 'Enter') $('crop-apply').click();
    return;
  }
  if (e.key === 'Escape' && !$('atalhos').hidden) { abrirAtalhos(false); return; }
  if (editando(e.target)) return;
  if (mod && !e.altKey) {
    const k = e.key.toLowerCase();
    if (k === 'z' && !e.shiftKey) irHistorico(-1);
    else if (k === 'z' || k === 'y') irHistorico(1);
    else if (k === 'o') input.click();
    else return;
    e.preventDefault();
    return;
  }
  if (e.altKey || mod || rodando) return;
  switch (e.key) {
    case 'r': $('rot-r').click(); break;
    case 'R': $('rot-l').click(); break;
    case 'h': case 'H': $('flip-h').click(); break;
    case 'v': case 'V': $('flip-v').click(); break;
    case 'c': case 'C': iniciarCorte(); break;
    case 'Delete': remover(itemSel()); break;
    case 'ArrowRight': case 'ArrowDown': if (!navegar(1)) return; break;
    case 'ArrowLeft': case 'ArrowUp': if (!navegar(-1)) return; break;
    case '?': abrirAtalhos(); break;
    default: return;
  }
  e.preventDefault();
});

// ================= processamento =================
function toast(msg, err) {
  const el = $('toast');
  el.textContent = msg; el.className = 'show' + (err ? ' err' : '');
  clearTimeout(el._t); el._t = setTimeout(() => el.className = err ? 'err' : '', 4500);
}

class Cancelado extends Error {}

function lerErro(xhrOuResp, corpo) {
  try { return JSON.parse(corpo).erro; } catch { return t('toast.fail', { s: xhrOuResp.status }); }
}

// envia com progresso de upload (fetch ainda não dá isso)
function postar(url, fd, onUpload, it, tipo = 'json') {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    if (it) it.xhr = xhr;
    xhr.open('POST', url);
    xhr.setRequestHeader('Accept-Language', LANG);
    xhr.responseType = tipo;
    xhr.upload.onprogress = e => e.lengthComputable && onUpload && onUpload(e.loaded / e.total);
    xhr.upload.onload = () => onUpload && onUpload(1);
    xhr.onerror = () => reject(new Error(t('toast.offline')));
    xhr.onabort = () => reject(new Cancelado());
    xhr.onload = async () => {
      if (it) it.xhr = null;
      if (xhr.status >= 400) {
        const corpo = tipo === 'blob' ? await xhr.response.text() : JSON.stringify(xhr.response);
        return reject(new Error(lerErro(xhr, corpo)));
      }
      resolve(xhr);
    };
    xhr.send(fd);
  });
}

function nomeDoArquivo(disp) {
  const m = (disp || '').match(/filename\*=UTF-8''([^;]+)/i) || (disp || '').match(/filename="?([^";]+)"?/i);
  return m ? decodeURIComponent(m[1]) : 'resultado';
}

const espera = ms => new Promise(r => setTimeout(r, ms));
const api = (url, opts = {}) => fetch(url, { ...opts, headers: { 'Accept-Language': LANG, ...(opts.headers || {}) } });

// uma imagem: envia para a fila do servidor, acompanha e baixa o resultado
async function processarItem(it, o) {
  const fd = new FormData();
  fd.append('imagem', it.file);
  fd.append('nome', nomeFinal(it));
  Object.entries(o).forEach(([k, v]) => fd.append(k, v));
  if (o.marca === 'logo' && marcaLogo) fd.append('marca_logo', marcaLogo.file);
  if (it.corte) fd.append('corte', textoCorte(it.corte));

  it.status = 'enviando'; it.prog = 0; atualizarItem(it);
  const xhr = await postar('/tarefas', fd, p => { it.prog = p * 100; atualizarItem(it); }, it);
  it.tarefa = xhr.response.id;
  it.aoEnviar && it.aoEnviar();
  if (cancelando) throw new Cancelado();

  for (;;) {
    let j;
    try {
      const r = await api('/tarefas/' + it.tarefa);
      if (r.status === 404) throw new Cancelado();
      j = await r.json();
    } catch (e) {
      if (e instanceof Cancelado) throw e;
      throw new Error(t('toast.offline'));
    }
    if (j.status === 'erro') { api('/tarefas/' + it.tarefa, { method: 'DELETE' }); throw new Error(j.erro); }
    if (j.status === 'cancelado') throw new Cancelado();
    if (j.status === 'pronto') break;
    it.status = j.status === 'fila' ? 'fila' : 'processando';
    it.posicao = j.posicao; it.etapa = j.etapa; it.prog = j.progresso * 100;
    atualizarItem(it);
    await espera(POLL_MS);
    if (cancelando) throw new Cancelado();
  }

  it.status = 'baixando'; atualizarItem(it);
  const r = await api(`/tarefas/${it.tarefa}/resultado`);
  if (!r.ok) throw new Error(lerErro(r, await r.text()));
  const h = {};
  ['Antes', 'Depois', 'Metodo', 'Rostos', 'Qualidade', 'Reduzida', 'Quadros', 'Animacao'].forEach(k => h[k] = r.headers.get('X-' + k));
  const blob = await r.blob();
  it.tarefa = null;
  return { blob, filename: nomeDoArquivo(r.headers.get('Content-Disposition')), h };
}

async function cancelar() {
  if (!rodando || cancelando) return;
  cancelando = true; botaoRodando();
  await Promise.all(itens.map(async it => {
    if (it.xhr) it.xhr.abort();
    if (it.tarefa) { try { await api('/tarefas/' + it.tarefa, { method: 'DELETE' }); } catch {} it.tarefa = null; }
  }));
}

$('go').addEventListener('click', async () => {
  if (rodando) return cancelar();
  if (!validar()) return;
  sairCorte();
  const o = opcoes();
  rodando = true; cancelando = false;
  $('go').classList.add('busy');
  pdfResult = null;
  itens.forEach(it => {
    if (it.result) URL.revokeObjectURL(it.result.url);
    Object.assign(it, { result: null, status: 'fila', prog: 0, erro: '', etapa: '', posicao: 0, tarefa: null });
  });
  render();

  try {
    if (o.formato === 'PDF') await gerarPdf(o);
    else await processarLote(o);
  } catch (e) {
    if (!(e instanceof Cancelado)) {
      itens.forEach(it => { if (it.status !== 'pronto') { it.status = 'erro'; it.erro = e.message; } });
      toast(e.message, true);
    }
  } finally {
    const foiCancelado = cancelando;
    rodando = false; cancelando = false;
    if (pdfResult === 'gerando') pdfResult = null;
    $('go').classList.remove('busy');
    if (foiCancelado) {
      itens.forEach(it => { if (!['pronto', 'erro'].includes(it.status)) it.status = 'cancelado'; });
      toast(t('toast.canceled', { n: itens.filter(i => i.result).length }));
    }
    render();
  }
});

async function processarLote(o) {
  const pendentes = [...itens];
  const todas = [];
  // até UPLOADS_SIMULTANEOS envios ao mesmo tempo; depois de enviada, a imagem só espera na fila do servidor
  const slot = async () => {
    while (pendentes.length && !cancelando) {
      const it = pendentes.shift();
      const enviada = new Promise(ok => { it.aoEnviar = ok; });
      todas.push(processarItem(it, o)
        .then(res => { it.result = { ...res, url: URL.createObjectURL(res.blob) }; it.status = 'pronto'; it.prog = 100; })
        .catch(e => {
          const canc = e instanceof Cancelado;
          it.status = canc ? 'cancelado' : 'erro';
          it.erro = canc ? '' : e.message;
        })
        .finally(() => {
          it.aoEnviar();
          render();
          if (itens.length === 1 && it.result) mostrarResultado(it);
        }));
      await enviada;
    }
  };
  await Promise.all(Array.from({ length: Math.min(UPLOADS_SIMULTANEOS, pendentes.length) }, slot));
  await Promise.all(todas);
  if (cancelando) throw new Cancelado();

  const ok = itens.filter(i => i.result).length, err = itens.filter(i => i.status === 'erro').length;
  if (err) toast(t('toast.partial', { ok, err, e: itens.find(i => i.erro)?.erro }), true);
  else if (itens.some(i => i.result?.h?.Animacao)) toast(t('toast.estatica'), true);
  else toast(itens.length > 1 ? t('toast.done', { n: ok }) : t('toast.done.1'));
  if (itens.length > 1 && ok) mostrarResultado(itens.find(i => i.id === selId && i.result) || itens.find(i => i.result));
}

// PDF junta todas as páginas numa resposta só (não passa pela fila)
async function gerarPdf(o) {
  pdfResult = 'gerando'; botaoRodando();
  const fd = new FormData();
  itens.forEach(it => { fd.append('imagens', it.file); fd.append('nomes', nomeFinal(it)); fd.append('cortes', textoCorte(it.corte)); });
  Object.entries(o).forEach(([k, v]) => fd.append(k, v));
  if (o.marca === 'logo' && marcaLogo) fd.append('marca_logo', marcaLogo.file);
  // o xhr fica no primeiro item para o botão Cancelar conseguir abortar
  const xhr = await postar('/processar', fd, p => {
    itens.forEach(it => { it.status = p < 1 ? 'enviando' : 'processando'; it.prog = p * 100; atualizarItem(it); });
  }, itens[0], 'blob');
  itens.forEach(it => { it.status = 'pronto'; it.prog = 100; });
  pdfResult = { blob: xhr.response, filename: nomeDoArquivo(xhr.getResponseHeader('Content-Disposition')) };
  pdfResult.url = URL.createObjectURL(pdfResult.blob);
  render();
  baixar(pdfResult.url, pdfResult.filename);
  toast(t('toast.pdf'));
}

function baixar(url, name) {
  const a = document.createElement('a');
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
}

$('zip-all').addEventListener('click', async () => {
  if (pdfResult && pdfResult.url) return baixar(pdfResult.url, pdfResult.filename);
  const prontos = itens.filter(i => i.result);
  const usados = new Set();
  const arquivos = [];
  for (const it of prontos) {
    let name = it.result.filename;
    const [base, ext] = [name.replace(/\.[^.]+$/, ''), (name.match(/\.[^.]+$/) || [''])[0]];
    for (let n = 2; usados.has(name.toLowerCase()); n++) name = `${base}_${n}${ext}`;
    usados.add(name.toLowerCase());
    arquivos.push({ name, data: new Uint8Array(await it.result.blob.arrayBuffer()) });
  }
  const url = URL.createObjectURL(criarZip(arquivos));
  baixar(url, 'revela.zip');
  setTimeout(() => URL.revokeObjectURL(url), 2000);
});

// ZIP sem compressão (as imagens já são comprimidas) — sem bibliotecas externas
const CRC = (() => { const tb = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; tb[n] = c >>> 0; } return tb; })();
const crc32 = d => { let c = 0xFFFFFFFF; for (let i = 0; i < d.length; i++) c = CRC[(c ^ d[i]) & 0xFF] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
function criarZip(files) {
  const enc = new TextEncoder();
  const partes = [], central = [];
  let off = 0;
  const now = new Date();
  const time = (now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1);
  const date = ((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();
  for (const f of files) {
    const name = enc.encode(f.name), crc = crc32(f.data), size = f.data.length;
    const lh = new DataView(new ArrayBuffer(30));
    lh.setUint32(0, 0x04034b50, true); lh.setUint16(4, 20, true); lh.setUint16(6, 0x0800, true); lh.setUint16(8, 0, true);
    lh.setUint16(10, time, true); lh.setUint16(12, date, true); lh.setUint32(14, crc, true);
    lh.setUint32(18, size, true); lh.setUint32(22, size, true); lh.setUint16(26, name.length, true); lh.setUint16(28, 0, true);
    partes.push(lh, name, f.data);
    const ch = new DataView(new ArrayBuffer(46));
    ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true); ch.setUint16(8, 0x0800, true);
    ch.setUint16(10, 0, true); ch.setUint16(12, time, true); ch.setUint16(14, date, true); ch.setUint32(16, crc, true);
    ch.setUint32(20, size, true); ch.setUint32(24, size, true); ch.setUint16(28, name.length, true);
    ch.setUint32(42, off, true);
    central.push(ch, name);
    off += 30 + name.length + size;
  }
  const cdSize = central.reduce((s, p) => s + p.byteLength, 0);
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true);
  end.setUint32(12, cdSize, true); end.setUint32(16, off, true);
  return new Blob([...partes, ...central, end], { type: 'application/zip' });
}

// ================= comparador =================
const NAVEGADOR_ABRE = /^image\/(png|jpeg|webp|avif|bmp|gif|x-icon|vnd\.microsoft\.icon)/;
let ultimoResultado = null;
function mostrarResultado(it) {
  if (!it || !it.result) return;
  ultimoResultado = it;
  const r = it.result, h = r.h;
  const visivel = NAVEGADOR_ABRE.test(r.blob.type);
  $('result').hidden = false;
  $('compare').hidden = !visivel;
  $('img-before').src = it.preview;
  $('img-after').src = visivel ? r.url : '';
  $('img-before').alt = t('res.antes'); $('img-after').alt = t('res.depois');
  const dl = $('download'); dl.href = r.url; dl.download = r.filename;
  $('download-label').textContent = t('res.download.f', { f: r.filename, s: kb(r.blob.size) });
  $('result-title').textContent = visivel ? t('res.title') : t('res.noprev');
  const x = s => esc((s || '').replace('x', '×'));
  const chips = [`<span class="chip">${esc(t('chip.antes'))} <b>${x(h.Antes)}</b></span>`,
    `<span class="chip ${h.Antes !== h.Depois ? 'hot' : ''}">${esc(t('chip.depois'))} <b>${x(h.Depois)}</b></span>`];
  if (h.Metodo) chips.push(`<span class="chip">${esc(t('chip.upscale'))} <b>${esc(METODO_NOME[h.Metodo] || h.Metodo)}</b></span>`);
  if (h.Rostos !== null) chips.push(`<span class="chip">${esc(t('chip.rostos'))} <b>${esc(h.Rostos)}</b></span>`);
  if (h.Qualidade) chips.push(`<span class="chip">${esc(t('chip.qualidade'))} <b>${esc(h.Qualidade)}</b></span>`);
  if (h.Reduzida) chips.push(`<span class="chip hot">${esc(t('chip.reduzida'))}</span>`);
  if (h.Quadros) chips.push(`<span class="chip">${esc(t('chip.animacao'))} <b>${esc(t('chip.quadros', { q: h.Quadros }))}</b></span>`);
  if (h.Animacao) chips.push(`<span class="chip hot">${esc(t('chip.estatica'))}</span>`);
  chips.push(`<span class="chip"><b>${kb(it.file.size)}</b> → <b>${kb(r.blob.size)}</b></span>`);
  $('chips').innerHTML = chips.join('');
}

const cmp = $('compare');
$('slider').addEventListener('input', e => cmp.style.setProperty('--pos', e.target.value + '%'));
cmp.addEventListener('mousemove', e => {
  const r = cmp.getBoundingClientRect();
  cmp.style.setProperty('--ox', ((e.clientX - r.left) / r.width * 100) + '%');
  cmp.style.setProperty('--oy', ((e.clientY - r.top) / r.height * 100) + '%');
});
$('zoom').addEventListener('click', () => { cmp.classList.toggle('zoom'); $('zoom').classList.toggle('on'); });

// ================= PWA =================
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
let installEvt = null;
window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); installEvt = e; $('install').hidden = false; });
$('install').addEventListener('click', async () => {
  if (!installEvt) return;
  installEvt.prompt();
  await installEvt.userChoice;
  installEvt = null; $('install').hidden = true;
});
window.addEventListener('appinstalled', () => toast(t('toast.installed')));

// avisa se o servidor cair (útil quando aberto como app instalado)
let servidorOk = true;
function pintarServidor() {
  $('srv').querySelector('.dot').classList.toggle('off', !servidorOk);
  $('srv').lastElementChild.textContent = servidorOk ? t('top.local') : t('top.offline');
}
async function ping() {
  try { servidorOk = (await fetch('/status', { cache: 'no-store' })).ok; } catch { servidorOk = false; }
  pintarServidor();
}
setInterval(ping, 15000);

// ================= idioma =================
function aplicarIdioma() {
  traduzirPagina();
  $('lang').value = LANG;
  notas();
  pintarServidor();
  render();
  if (ultimoResultado && !$('result').hidden) mostrarResultado(ultimoResultado);
}
function aplicarIdiomaTudo() {
  aplicarIdioma();
  renderPresets();
  if (!$('atalhos').hidden) abrirAtalhos(true);
}
$('lang').addEventListener('change', e => { mudarIdioma(e.target.value); aplicarIdiomaTudo(); });

// ================= início =================
PADRAO = estado(false);
try {
  const salvo = JSON.parse(localStorage.getItem(CHAVE_CONFIG) || 'null');
  if (salvo) aplicarEstado(salvo, { silencioso: true });
} catch {}
restaurarLogo();
aplicarIdiomaTudo();
gravarHistorico();
