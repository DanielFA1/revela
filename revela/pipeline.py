"""Pipeline de processamento: tudo que acontece com uma imagem entre o upload e o download."""
import io
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageSequence, ImageStat

from . import ia
from .config import config
from .i18n import Erro
from .ia.util import juntar_alpha, normalizar_modo, separar_alpha
from .progresso import reportar, subetapa

try:  # fotos de iPhone (HEIC/HEIF)
    from pillow_heif import register_heif_opener
    register_heif_opener()
    TEM_HEIF = True
except ImportError:
    TEM_HEIF = False

EXTENSOES = {'PNG': 'png', 'JPEG': 'jpg', 'WEBP': 'webp', 'AVIF': 'avif', 'BMP': 'bmp',
             'ICO': 'ico', 'GIF': 'gif', 'TIFF': 'tiff', 'HEIF': 'heic', 'PDF': 'pdf'}
MIMES = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'WEBP': 'image/webp', 'AVIF': 'image/avif',
         'BMP': 'image/bmp', 'ICO': 'image/x-icon', 'GIF': 'image/gif', 'TIFF': 'image/tiff',
         'HEIF': 'image/heic', 'PDF': 'application/pdf'}
FORMATOS_SAIDA = {'ORIGINAL', 'PNG', 'JPEG', 'WEBP', 'AVIF', 'GIF', 'TIFF', 'BMP', 'ICO', 'PDF'}
COM_PERDA = {'JPEG', 'WEBP', 'AVIF', 'HEIF'}
SEM_ALPHA = {'JPEG', 'BMP', 'PDF'}
ANIMADOS = {'GIF', 'WEBP', 'PNG'}          # formatos de saída que guardam animação
PROPORCOES = {'1:1': 1, '4:3': 4 / 3, '3:4': 3 / 4, '3:2': 3 / 2, '2:3': 2 / 3,
              '16:9': 16 / 9, '9:16': 9 / 16, '4:5': 4 / 5}
PROPORCAO_MODOS = {'cortar', 'completar'}
BORDA_LADOS = {'todos', 'laterais', 'vertical'}
MARCAS = {'', 'texto', 'logo'}
MARCA_POSICOES = {'tl', 't', 'tr', 'l', 'c', 'r', 'bl', 'b', 'br', 'mosaico'}
MARCA_LOGO_MAX = 10 * 1024 * 1024
FONTE = Path(__file__).parent / 'static' / 'fonts' / 'bricolage-grotesque-latin.woff2'


def _arred(v):
    """Arredonda como o Math.round do navegador (a prévia faz a mesma conta)."""
    return int(v + 0.5)


@dataclass
class Opcoes:
    formato: str = 'PNG'
    qualidade: int = 90
    alvo_kb: int = 0                # 0 = sem limite
    remover_metadados: bool = True
    # geometria
    rotacao: int = 0                # 0/90/180/270, sentido horário
    espelhar_h: bool = False
    espelhar_v: bool = False
    proporcao: str = ''             # '' = livre
    proporcao_modo: str = 'cortar'  # 'cortar' corta o excesso; 'completar' preenche com a cor da borda
    corte: tuple | None = None      # corte manual (x, y, largura, altura) em frações da imagem original
    redim_modo: str = ''            # '', 'px', 'pct'
    largura: int = 0
    altura: int = 0
    percentual: int = 100
    # ajustes
    auto_ajuste: bool = False       # autocontraste por canal
    brilho: float = 1.0
    contraste: float = 1.0
    saturacao: float = 1.0
    pb: bool = False                # preto e branco
    temperatura: int = 0            # -100 (frio) a 100 (quente)
    realce: float = 0.0             # nitidez, 0 a 1
    desfoque: float = 0.0           # 0 a 20 (milésimos do maior lado)
    # IA
    escala: int = 1
    metodo: str = 'realesrgan'
    nitidez: float = 0.4
    rostos: bool = False
    remover_fundo: bool = False
    fundo: str = ''                 # '' = transparente, ou '#rrggbb'
    # borda (margem em volta da imagem, que fica centralizada)
    borda: int = 0                  # espessura em % do maior lado; 0 = sem borda
    borda_lados: str = 'todos'      # 'todos', 'laterais' ou 'vertical' (topo e base)
    borda_cor: str = 'auto'         # 'auto' = cor da beirada da imagem, '' = transparente, ou '#rrggbb'
    # marca d'água
    marca: str = ''                 # '', 'texto' ou 'logo'
    marca_texto: str = ''
    marca_tam: int = 6              # altura em % do menor lado
    marca_opacidade: int = 60       # %
    marca_pos: str = 'br'           # tl t tr l c r bl b br, ou 'mosaico'
    marca_cor: str = '#ffffff'
    marca_logo: bytes | None = field(default=None, repr=False)

    @classmethod
    def do_form(cls, f):
        def num(k, padrao, tipo=int, lo=None, hi=None):
            try:
                v = tipo(f.get(k, padrao) or padrao)
            except (TypeError, ValueError):
                raise Erro('valor_invalido', campo=k) from None
            if lo is not None:
                v = max(lo, v)
            if hi is not None:
                v = min(hi, v)
            return v

        def flag(k):
            return f.get(k, '0') in ('1', 'true', 'on')

        o = cls(
            formato=f.get('formato', 'PNG').upper(),
            qualidade=num('qualidade', 90, int, 1, 100),
            alvo_kb=num('alvo_kb', 0, int, 0, 100_000),
            remover_metadados=f.get('remover_metadados', '1') in ('1', 'true', 'on'),
            rotacao=num('rotacao', 0) % 360,
            espelhar_h=flag('espelhar_h'),
            espelhar_v=flag('espelhar_v'),
            proporcao=f.get('proporcao', ''),
            proporcao_modo=f.get('proporcao_modo', 'cortar') or 'cortar',
            redim_modo=f.get('redim_modo', ''),
            largura=num('largura', 0, int, 0, 20000),
            altura=num('altura', 0, int, 0, 20000),
            percentual=num('percentual', 100, int, 1, 1000),
            auto_ajuste=flag('auto_ajuste'),
            brilho=num('brilho', 1.0, float, 0, 3),
            contraste=num('contraste', 1.0, float, 0, 3),
            saturacao=num('saturacao', 1.0, float, 0, 3),
            pb=flag('pb'),
            temperatura=num('temperatura', 0, int, -100, 100),
            realce=num('realce', 0.0, float, 0, 1),
            desfoque=num('desfoque', 0.0, float, 0, 20),
            escala=num('escala', 1, int, 1, 4),
            metodo=f.get('metodo', 'realesrgan'),
            nitidez=num('nitidez', 0.4, float, 0, 1),
            rostos=flag('rostos'),
            remover_fundo=flag('remover_fundo'),
            fundo=f.get('fundo', ''),
            borda=num('borda', 0, int, 0, 50),
            borda_lados=f.get('borda_lados', 'todos') or 'todos',
            borda_cor=f.get('borda_cor', 'auto'),
            marca=f.get('marca', ''),
            marca_texto=(f.get('marca_texto', '') or '').strip()[:200],
            marca_tam=num('marca_tam', 6, int, 1, 50),
            marca_opacidade=num('marca_opacidade', 60, int, 5, 100),
            marca_pos=f.get('marca_pos', 'br') or 'br',
            marca_cor=f.get('marca_cor', '#ffffff') or '#ffffff',
            corte=ler_corte(f.get('corte', '')),
        )
        if o.formato not in FORMATOS_SAIDA:
            raise Erro('formato_invalido', formato=o.formato[:20])
        if o.proporcao and o.proporcao not in PROPORCOES:
            raise Erro('proporcao_invalida', proporcao=o.proporcao[:20])
        for cor in (o.fundo, '' if o.borda_cor == 'auto' else o.borda_cor, o.marca_cor):
            if cor and not _cor_valida(cor):
                raise Erro('cor_invalida')
        for campo, valor, validos in (('proporcao_modo', o.proporcao_modo, PROPORCAO_MODOS),
                                      ('borda_lados', o.borda_lados, BORDA_LADOS),
                                      ('marca', o.marca, MARCAS),
                                      ('marca_pos', o.marca_pos, MARCA_POSICOES)):
            if valor not in validos:
                raise Erro('valor_invalido', campo=campo)
        if o.marca == 'texto' and not o.marca_texto:
            o.marca = ''
        return o

    def com_corte(self, texto):
        """Cópia com o corte manual de um arquivo específico (vazio = mantém o atual)."""
        return replace(self, corte=ler_corte(texto)) if texto else self

    def com_logo(self, dados):
        """Cópia com a imagem do logo da marca d'água (já validada)."""
        if self.marca != 'logo':
            return self
        if not dados:
            raise Erro('marca_sem_logo')
        if len(dados) > MARCA_LOGO_MAX:
            raise Erro('marca_logo_grande', mb=MARCA_LOGO_MAX // (1024 * 1024))
        with Image.open(io.BytesIO(dados)) as logo:
            verificar_tamanho(logo)
            logo.load()
        return replace(self, marca_logo=dados)


def _cor_valida(cor):
    return len(cor) == 7 and cor.startswith('#') and all(c in '0123456789abcdefABCDEF' for c in cor[1:])


def _rgb(cor):
    return tuple(int(cor[i:i + 2], 16) for i in (1, 3, 5))


def ler_corte(texto):
    """'x,y,w,h' em frações (0–1) da imagem original, antes de girar/espelhar."""
    if not texto:
        return None
    try:
        x, y, w, h = (float(v) for v in texto.split(','))
    except ValueError:
        raise Erro('corte_invalido') from None
    if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1 and x + w <= 1.0001 and y + h <= 1.0001):
        raise Erro('corte_invalido')
    if (x, y, w, h) == (0, 0, 1, 1):
        return None
    return x, y, w, h


def _cortar_manual(img, corte):
    x, y, cw, ch = corte
    w, h = img.size
    x0, y0 = round(x * w), round(y * h)
    x1, y1 = min(w, max(x0 + 1, round((x + cw) * w))), min(h, max(y0 + 1, round((y + ch) * h)))
    return img.crop((x0, y0, x1, y1))


# ---------------------------------------------------------------- etapas

def _cortar_proporcao(img, prop):
    alvo = PROPORCOES[prop]
    w, h = img.size
    if w / h > alvo:
        nw = round(h * alvo)
        x = (w - nw) // 2
        return img.crop((x, 0, x + nw, h))
    nh = round(w / alvo)
    y = (h - nh) // 2
    return img.crop((0, y, w, y + nh))


def _redimensionar(img, o):
    w, h = img.size
    if o.redim_modo == 'pct' and o.percentual != 100:
        nw, nh = round(w * o.percentual / 100), round(h * o.percentual / 100)
    elif o.redim_modo == 'px' and (o.largura or o.altura):
        if o.largura and o.altura:   # cabe dentro da caixa, mantendo proporção
            f = min(o.largura / w, o.altura / h)
        else:
            f = o.largura / w if o.largura else o.altura / h
        nw, nh = round(w * f), round(h * f)
    else:
        return img
    nw, nh = max(1, nw), max(1, nh)
    if nw * nh / 1e6 > config.max_saida_mp:
        raise Erro('limite_saida', w=nw, h=nh, limite=config.max_saida_mp)
    return img.resize((nw, nh), Image.LANCZOS)


def _canal(banda, fator):
    return banda.point(lambda v: min(255, int(v * fator + 0.5)))


def _ajustar(img, o):
    """Ajustes de cor e foco, na mesma ordem que a prévia do navegador aplica."""
    if not (o.auto_ajuste or o.pb or o.temperatura or o.realce or o.desfoque
            or (o.brilho, o.contraste, o.saturacao) != (1.0, 1.0, 1.0)):
        return img
    rgb, alpha = separar_alpha(img)
    if o.auto_ajuste:
        rgb = ImageOps.autocontrast(rgb, cutoff=0.5)
    if o.brilho != 1.0:
        rgb = ImageEnhance.Brightness(rgb).enhance(o.brilho)
    if o.contraste != 1.0:
        rgb = ImageEnhance.Contrast(rgb).enhance(o.contraste)
    if o.saturacao != 1.0:
        rgb = ImageEnhance.Color(rgb).enhance(o.saturacao)
    if o.pb:
        rgb = ImageOps.grayscale(rgb).convert('RGB')
    if o.temperatura:
        k = o.temperatura / 100 * 0.2
        r, g, b = rgb.split()
        rgb = Image.merge('RGB', (_canal(r, 1 + k), g, _canal(b, 1 - k)))
    if o.realce:
        a = o.realce * 0.6
        rgb = rgb.filter(ImageFilter.Kernel((3, 3), [0, -a, 0, -a, 1 + 4 * a, -a, 0, -a, 0], scale=1))
    if o.desfoque:
        rgb = rgb.filter(ImageFilter.GaussianBlur(o.desfoque / 1000 * max(rgb.size)))
    return juntar_alpha(rgb, alpha)


# ---------------------------------------------------------------- borda e proporção por preenchimento

def margens_borda(w, h, pct, lados):
    """(esquerda/direita, topo/base) em pixels. A espessura é a mesma nos lados escolhidos."""
    m = _arred(max(w, h) * pct / 100)
    return (0 if lados == 'vertical' else m), (0 if lados == 'laterais' else m)


def cor_da_beirada(img, lados):
    """Cor predominante (mediana) da beirada nos lados que vão receber a borda.
    Retorna (r, g, b), ou None se a beirada for transparente."""
    w, h = img.size
    t = max(1, _arred(min(w, h) * 0.02))
    faixas = []
    if lados != 'vertical':
        faixas += [(0, 0, t, h), (w - t, 0, w, h)]
    if lados != 'laterais':
        faixas += [(0, 0, w, t), (0, h - t, w, h)]
    hist = None
    for caixa in faixas:
        hh = img.crop(caixa).histogram()
        hist = hh if hist is None else [a + b for a, b in zip(hist, hh, strict=True)]
    med = ImageStat.Stat(hist).median
    if img.mode == 'RGBA' and med[3] < 128:
        return None
    return tuple(med[:3])


def _cor_moldura(img, o, lados):
    if o.borda_cor == 'auto':
        return cor_da_beirada(img, lados)
    return _rgb(o.borda_cor) if o.borda_cor else None


def _molduras(img, o, cache):
    """Borda em volta e/ou preenchimento até a proporção escolhida, com a imagem no meio.
    `cache` guarda as cores escolhidas no primeiro quadro (animações não piscam)."""
    w, h = img.size
    mx, my = margens_borda(w, h, o.borda, o.borda_lados) if o.borda else (0, 0)
    W, H = w + 2 * mx, h + 2 * my
    pl = pr = pt = pb = 0
    if o.proporcao and o.proporcao_modo == 'completar':
        r = PROPORCOES[o.proporcao]
        if W / H > r:
            extra = max(0, _arred(W / r) - H)
            pt, pb = extra // 2, extra - extra // 2
        else:
            extra = max(0, _arred(H * r) - W)
            pl, pr = extra // 2, extra - extra // 2
    preenche = bool(pl or pr or pt or pb)
    if not (mx or my or preenche):
        return img
    tw, th = W + pl + pr, H + pt + pb
    if tw * th / 1e6 > config.max_saida_mp:
        raise Erro('limite_saida', w=tw, h=th, limite=config.max_saida_mp)

    if 'borda' not in cache:
        cache['borda'] = _cor_moldura(img, o, o.borda_lados) if (mx or my) else None
    if 'preenche' not in cache:
        lados = 'laterais' if (pl or pr) else 'vertical'
        coberto = (lados == 'laterais' and mx) or (lados == 'vertical' and my)
        cache['preenche'] = cache['borda'] if coberto else (_cor_moldura(img, o, lados) if preenche else None)
    cor_b, cor_p = cache['borda'], cache['preenche']

    transparente = img.mode == 'RGBA' or ((mx or my) and cor_b is None) or (preenche and cor_p is None)
    modo = 'RGBA' if transparente else 'RGB'

    def px(cor):
        return (0, 0, 0, 0) if cor is None else (cor + ((255,) if modo == 'RGBA' else ()))

    tela = Image.new(modo, (tw, th), px(cor_p if preenche else cor_b))
    if preenche and (mx or my) and cor_b != cor_p:
        tela.paste(px(cor_b), (pl, pt, pl + W, pt + H))
    tela.paste(img.convert(modo), (pl + mx, pt + my))
    return tela


# ---------------------------------------------------------------- marca d'água

@lru_cache(maxsize=8)
def _fonte(tamanho):
    try:
        f = ImageFont.truetype(str(FONTE), tamanho)
        f.set_variation_by_name('Bold')
        return f
    except OSError:
        return ImageFont.load_default(size=tamanho)


def _so_latin(texto):
    return all(ord(c) < 0x250 or c in '’“”–—…•€©®™' for c in texto)


def _marca_imagem(o, w, h):
    """A marca já no tamanho e opacidade finais, como imagem RGBA."""
    alvo = max(4, _arred(min(w, h) * o.marca_tam / 100))
    opac = o.marca_opacidade / 100
    if o.marca == 'texto':
        fonte = _fonte(alvo) if _so_latin(o.marca_texto) else ImageFont.load_default(size=alvo)
        x0, y0, x1, y1 = fonte.getbbox(o.marca_texto)
        marca = Image.new('RGBA', (max(1, x1 - x0), max(1, y1 - y0)), (0, 0, 0, 0))
        ImageDraw.Draw(marca).text((-x0, -y0), o.marca_texto, font=fonte,
                                   fill=_rgb(o.marca_cor) + (_arred(255 * opac),))
        return marca
    with Image.open(io.BytesIO(o.marca_logo)) as logo:
        logo = normalizar_modo(ImageOps.exif_transpose(logo)).convert('RGBA')
    escala = alvo / logo.height
    logo = logo.resize((max(1, _arred(logo.width * escala)), alvo), Image.LANCZOS)
    if opac < 1:
        logo.putalpha(logo.getchannel('A').point(lambda v: _arred(v * opac)))
    return logo


def posicoes_marca(pos, w, h, mw, mh):
    """Cantos superiores esquerdos onde a marca vai (uma, ou várias no mosaico)."""
    margem = _arred(min(w, h) * 0.03)
    if pos == 'mosaico':
        passo_x, passo_y = max(1, _arred(mw * 1.6)), max(1, _arred(mh * 2.6))
        pontos = []
        for i, y in enumerate(range(-mh, h + mh, passo_y)):
            desloc = (passo_x // 2) * (i % 2)
            pontos += [(x + desloc, y) for x in range(-mw, w + mw, passo_x)]
        return pontos
    x = {'l': margem, 'c': (w - mw) // 2, 'r': w - mw - margem}[
        'l' if pos in ('tl', 'l', 'bl') else 'r' if pos in ('tr', 'r', 'br') else 'c']
    y = {'t': margem, 'c': (h - mh) // 2, 'b': h - mh - margem}[
        't' if pos in ('tl', 't', 'tr') else 'b' if pos in ('bl', 'b', 'br') else 'c']
    return [(x, y)]


def _marca_dagua(img, o, cache):
    chave = ('marca', img.size)
    if chave not in cache:
        marca = _marca_imagem(o, *img.size)
        if o.marca_pos == 'mosaico':
            marca = marca.rotate(30, expand=True, resample=Image.BICUBIC)
        cache[chave] = marca
    marca = cache[chave]
    modo = img.mode
    base = img.convert('RGBA')
    # as marcas não se sobrepõem (nem no mosaico): colar sem máscara mantém a opacidade certa
    camada = Image.new('RGBA', base.size, (0, 0, 0, 0))
    for x, y in posicoes_marca(o.marca_pos, img.width, img.height, marca.width, marca.height):
        camada.paste(marca, (x, y))
    base.alpha_composite(camada)
    return base if modo == 'RGBA' else base.convert(modo)


# ---------------------------------------------------------------- processar

def _achatar(img, cor=(255, 255, 255)):
    """Remove a transparência pintando um fundo sólido."""
    if img.mode != 'RGBA':
        return img.convert('RGB')
    fundo = Image.new('RGB', img.size, cor)
    fundo.paste(img, mask=img.getchannel('A'))
    return fundo


def processar(img, o, info):
    """Aplica todas as etapas na ordem certa. `info` recebe dados para a interface."""
    info.setdefault('antes', f'{img.width}x{img.height}')
    cache = info.setdefault('_cache', {})
    reportar('preparando')
    img = normalizar_modo(ImageOps.exif_transpose(img))

    # 1. geometria e ajustes (o corte manual vale para a imagem como o usuário a vê antes de girar)
    if o.corte:
        img = _cortar_manual(img, o.corte)
    if o.rotacao:
        img = img.rotate(-o.rotacao, expand=True)
    if o.espelhar_h:
        img = ImageOps.mirror(img)
    if o.espelhar_v:
        img = ImageOps.flip(img)
    if o.proporcao and not o.corte and o.proporcao_modo == 'cortar':
        img = _cortar_proporcao(img, o.proporcao)
    img = _ajustar(img, o)

    # 2. IA — upscale antes dos rostos: assim o GFPGAN trabalha numa área maior
    if o.escala > 1:
        reportar('upscale')
        img, info['metodo'] = ia.upscale.upscale(img, o.escala, o.metodo, o.nitidez)
    if o.rostos:
        reportar('rostos')
        img, info['rostos'] = ia.rostos.restaurar(img)
    if o.remover_fundo:
        reportar('fundo')
        img = ia.fundo.remover(img)
        if o.fundo:
            img = _achatar(img, _rgb(o.fundo))

    # 3. borda e preenchimento até a proporção (antes do redimensionamento: o tamanho pedido já os inclui)
    if o.borda or (o.proporcao and o.proporcao_modo == 'completar'):
        img = _molduras(img, o, cache)

    # 4. tamanho final e marca d'água (por último, para ter o tamanho certo na saída)
    img = _redimensionar(img, o)
    if o.marca:
        img = _marca_dagua(img, o, cache)
    return img


# ---------------------------------------------------------------- animação

@dataclass
class Animacao:
    """Quadros já processados de um GIF/WEBP/PNG animado."""
    quadros: list
    duracoes: list
    loop: int = 0

    @property
    def size(self):
        return self.quadros[0].size

    @property
    def width(self):
        return self.quadros[0].width

    @property
    def height(self):
        return self.quadros[0].height

    def mapear(self, fn):
        return Animacao([fn(q) for q in self.quadros], self.duracoes, self.loop)


def _mapear(img, fn):
    return img.mapear(fn) if isinstance(img, Animacao) else fn(img)


def _processar_animacao(img, o, info):
    n = img.n_frames
    quadros, duracoes = [], []
    for i, q in enumerate(ImageSequence.Iterator(img)):
        with subetapa('quadros', i, n):
            duracoes.append(q.info.get('duration') or img.info.get('duration') or 100)
            quadros.append(processar(q.copy(), o, info))
    info['quadros'] = n
    return Animacao(quadros, duracoes, img.info.get('loop', 0))


# ---------------------------------------------------------------- salvar

def _salvar(img, fmt, qualidade, extras):
    buf = io.BytesIO()
    opts = dict(extras)
    if fmt in COM_PERDA:
        opts['quality'] = qualidade
    if fmt == 'PNG':
        opts['optimize'] = True
    if fmt == 'WEBP':
        opts['method'] = 5
    if fmt == 'TIFF':
        opts['compression'] = 'tiff_lzw'
    if fmt == 'ICO':
        opts['sizes'] = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256) if s <= max(img.size)] or [(16, 16)]
    if isinstance(img, Animacao):
        opts.update(save_all=True, append_images=img.quadros[1:], duration=img.duracoes, loop=img.loop)
        if fmt == 'GIF':
            opts['disposal'] = 2
        if fmt == 'PNG':
            opts.pop('optimize')
        img = img.quadros[0]
    img.save(buf, format=fmt, **opts)
    return buf.getvalue()


def salvar(img, fmt, o, metadados, info):
    """Codifica a imagem. Se houver alvo de tamanho, procura a melhor qualidade que cabe."""
    reportar('salvando')
    if fmt in SEM_ALPHA:
        img = _mapear(img, _achatar)
    if fmt == 'ICO' and max(img.size) > 256:
        img = img.copy()
        img.thumbnail((256, 256), Image.LANCZOS)

    extras = {}
    if metadados.get('icc_profile') and fmt not in ('BMP', 'ICO', 'GIF'):
        extras['icc_profile'] = metadados['icc_profile']  # perfil de cor não é dado pessoal
    if not o.remover_metadados and metadados.get('exif') and fmt in ('JPEG', 'WEBP', 'PNG', 'AVIF', 'HEIF', 'TIFF'):
        extras['exif'] = metadados['exif']

    dados = _salvar(img, fmt, o.qualidade, extras)
    alvo = o.alvo_kb * 1024
    if not alvo or len(dados) <= alvo:
        info['qualidade'] = o.qualidade if fmt in COM_PERDA else ''
        return dados

    # --- compressão até o tamanho desejado ---
    melhor, q_melhor = None, None
    atual = img
    for _ in range(10):  # se nem a menor qualidade couber, reduz a resolução e tenta de novo
        if fmt in COM_PERDA:
            lo, hi = 5, o.qualidade
            while lo <= hi:
                q = (lo + hi) // 2
                d = _salvar(atual, fmt, q, extras)
                if len(d) <= alvo:
                    melhor, q_melhor, lo = d, q, q + 1
                else:
                    hi = q - 1
        elif fmt == 'PNG' and not isinstance(atual, Animacao):
            pal = atual.quantize(256, method=Image.Quantize.FASTOCTREE) if atual.mode == 'RGBA' \
                else atual.quantize(256)
            d = _salvar(pal, fmt, 0, extras)
            if len(d) <= alvo:
                melhor, q_melhor = d, 'paleta 256 cores'
        else:  # GIF, TIFF, BMP, ICO: só reduzindo a resolução
            d = _salvar(atual, fmt, 0, extras)
            if len(d) <= alvo:
                melhor = d
        if melhor:
            break
        novo = (max(1, int(atual.width * .85)), max(1, int(atual.height * .85)))
        atual = _mapear(atual, lambda q, novo=novo: q.resize(novo, Image.LANCZOS))

    if not melhor:
        raise Erro('alvo_impossivel', kb=o.alvo_kb)
    info['qualidade'] = q_melhor or ''
    if atual is not img:
        info['depois'] = f'{atual.width}x{atual.height}'
        info['reduzida'] = '1'
    return melhor


def verificar_tamanho(img):
    """Recusa imagens gigantes antes de decodificar (o cabeçalho já traz as dimensões)."""
    mp = img.width * img.height / 1e6
    if mp > config.max_entrada_mp:
        raise Erro('limite_entrada', w=img.width, h=img.height, mp=f'{mp:.0f}', limite=config.max_entrada_mp)


def abrir(arquivo):
    img = Image.open(arquivo)
    verificar_tamanho(img)
    quadros = getattr(img, 'n_frames', 1) if getattr(img, 'is_animated', False) else 1
    if quadros > 1 and quadros * img.width * img.height / 1e6 > config.max_entrada_mp * 4:
        raise Erro('animacao_grande', n=quadros, limite=config.max_entrada_mp * 4)
    img.load()
    exif = img.getexif()
    if exif:
        exif[0x0112] = 1  # a rotação já é aplicada nos pixels (exif_transpose)
    meta = {'exif': exif.tobytes() if exif else None,
            'icc_profile': img.info.get('icc_profile'), 'formato': img.format, 'quadros': quadros}
    return img, meta


def formato_saida(o, meta):
    fmt = o.formato
    if fmt == 'ORIGINAL':
        fmt = meta['formato'] if meta['formato'] in EXTENSOES and meta['formato'] != 'PDF' else 'PNG'
        if fmt == 'HEIF' and not TEM_HEIF:
            fmt = 'JPEG'
    return fmt


def executar(arquivo, o):
    """Abre, processa e codifica um arquivo. Retorna (bytes, formato, info)."""
    info = {}
    img, meta = abrir(arquivo)
    fmt = formato_saida(o, meta)
    if meta['quadros'] > 1 and fmt in ANIMADOS:
        img = _processar_animacao(img, o, info)
    else:
        if meta['quadros'] > 1:
            info['animacao'] = '1'  # o formato escolhido não guarda animação: só o 1º quadro
        img = processar(img, o, info)
    info.setdefault('depois', f'{img.width}x{img.height}')
    dados = salvar(img, fmt, o, meta, info)
    info.pop('_cache', None)
    return dados, fmt, info


def gerar_pdf(imagens):
    paginas = [_achatar(i) for i in imagens]
    buf = io.BytesIO()
    paginas[0].save(buf, format='PDF', save_all=True, append_images=paginas[1:], resolution=150)
    return buf.getvalue()


def miniatura(arquivo, lado=1024):
    """JPEG reduzido para o navegador mostrar formatos que ele não abre (HEIC, TIFF…)."""
    img = Image.open(arquivo)
    verificar_tamanho(img)
    img = ImageOps.exif_transpose(img)
    img = normalizar_modo(img)
    img.thumbnail((lado, lado), Image.LANCZOS)
    buf = io.BytesIO()
    _achatar(img, (240, 236, 228)).save(buf, format='JPEG', quality=85)
    return buf.getvalue(), f'{img.width}x{img.height}'
