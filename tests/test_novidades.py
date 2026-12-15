"""Proporção por preenchimento, novos ajustes, marca d'água, animações e formatos GIF/TIFF."""
import io

import pytest
from conftest import abrir, gerar
from PIL import Image, ImageSequence


def _png(img):
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)
    return buf


def _animado(fmt='GIF', n=4, size=(60, 40)):
    quadros = [Image.new('RGB', size, ((i * 60) % 256, 80, 200 - i * 40)) for i in range(n)]
    buf = io.BytesIO()
    quadros[0].save(buf, fmt, save_all=True, append_images=quadros[1:], duration=[100 + i * 10 for i in range(n)], loop=0)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------- proporção

def test_completar_proporcao_sem_cortar(enviar):
    # 120x80 em 1:1 completando: vira 120x120 com faixas em cima e embaixo, na cor da beirada
    img = abrir(enviar(proporcao='1:1', proporcao_modo='completar', formato='PNG')).convert('RGB')
    assert img.size == (120, 120)
    assert img.getpixel((60, 2)) == (200, 50, 50)


def test_completar_com_cor_e_borda(enviar):
    # borda 10% em volta (144x104) e completa para 9:16 com branco
    img = abrir(enviar(proporcao='9:16', proporcao_modo='completar', borda=10, borda_cor='#ffffff',
                       formato='PNG')).convert('RGB')
    assert img.size == (144, 256)
    assert img.getpixel((72, 5)) == (255, 255, 255)


def test_completar_transparente(enviar):
    img = abrir(enviar(proporcao='16:9', proporcao_modo='completar', borda_cor='', formato='PNG'))
    assert img.size == (142, 80) and img.mode == 'RGBA'
    assert img.getpixel((0, 40))[3] == 0


def test_completar_ignora_o_corte_por_proporcao_mas_respeita_o_manual(enviar):
    r = enviar([(gerar(size=(640, 480)), 'a.png')], corte='0,0,0.5,1', proporcao='1:1', proporcao_modo='completar')
    assert abrir(r).size == (480, 480)


def test_proporcao_modo_invalido(enviar):
    assert enviar(proporcao='1:1', proporcao_modo='esticar').status_code == 400


# ---------------------------------------------------------------- ajustes

def test_preto_e_branco(enviar):
    img = abrir(enviar(pb=1, formato='PNG')).convert('RGB')
    r, g, b = img.getpixel((3, 3))
    assert r == g == b


def test_temperatura(enviar):
    quente = abrir(enviar(temperatura=100, formato='PNG')).convert('RGB').getpixel((3, 3))
    frio = abrir(enviar(temperatura=-100, formato='PNG')).convert('RGB').getpixel((3, 3))
    assert quente[0] > frio[0] and quente[2] < frio[2]


@pytest.mark.parametrize('campo,valor', [('realce', 1), ('desfoque', 10), ('auto_ajuste', 1)])
def test_ajustes_de_foco_e_auto(enviar, campo, valor):
    r = enviar(**{campo: valor, 'formato': 'PNG'})
    assert r.status_code == 200 and abrir(r).size == (120, 80)


def test_desfoque_muda_a_imagem(enviar):
    a = abrir(enviar(formato='PNG')).convert('RGB').tobytes()
    b = abrir(enviar(desfoque=10, formato='PNG')).convert('RGB').tobytes()
    assert a != b


# ---------------------------------------------------------------- marca d'água

def test_marca_texto(enviar):
    base = Image.new('RGB', (400, 300), (0, 0, 0))
    img = abrir(enviar([(_png(base), 'a.png')], marca='texto', marca_texto='Revela', marca_tam=10,
                       marca_opacidade=100, marca_cor='#ffffff', marca_pos='br', formato='PNG')).convert('RGB')
    assert img.size == (400, 300)
    canto = img.crop((200, 200, 400, 300))
    assert canto.getextrema()[0][1] > 200        # o texto branco está no canto inferior direito
    assert img.crop((0, 0, 200, 150)).getextrema()[0][1] == 0   # e nada no superior esquerdo


def test_marca_mosaico_cobre_a_imagem(enviar):
    base = Image.new('RGB', (400, 300), (0, 0, 0))
    img = abrir(enviar([(_png(base), 'a.png')], marca='texto', marca_texto='Revela', marca_tam=8,
                       marca_opacidade=100, marca_pos='mosaico', formato='PNG')).convert('L')
    quadrantes = [img.crop((x, y, x + 200, y + 150)) for x in (0, 200) for y in (0, 150)]
    assert all(q.getextrema()[1] > 100 for q in quadrantes)


def test_marca_logo(client):
    base = Image.new('RGB', (400, 300), (0, 0, 0))
    logo = Image.new('RGBA', (50, 50), (255, 0, 0, 255))
    r = client.post('/processar', content_type='multipart/form-data', data={
        'imagens': [(_png(base), 'a.png')], 'marca_logo': (_png(logo), 'logo.png'),
        'marca': 'logo', 'marca_tam': '20', 'marca_opacidade': '100', 'marca_pos': 'c', 'formato': 'PNG'})
    assert r.status_code == 200, r.get_json()
    img = abrir(r).convert('RGB')
    assert img.getpixel((200, 150)) == (255, 0, 0)
    assert img.getpixel((10, 10)) == (0, 0, 0)


def test_marca_logo_sem_arquivo(enviar):
    assert enviar(marca='logo').status_code == 400


def test_marca_logo_na_fila(client):
    logo = Image.new('RGBA', (20, 20), (0, 255, 0, 255))
    r = client.post('/tarefas', content_type='multipart/form-data', data={
        'imagem': (gerar(), 'a.png'), 'marca_logo': (_png(logo), 'l.png'), 'marca': 'logo'})
    assert r.status_code == 202


def test_marca_texto_vazio_e_ignorado(enviar):
    assert enviar(marca='texto', marca_texto='   ').status_code == 200


# ---------------------------------------------------------------- animação

@pytest.mark.parametrize('saida', ['GIF', 'WEBP', 'PNG', 'ORIGINAL'])
def test_animacao_preservada(enviar, saida):
    r = enviar([(_animado(), 'a.gif')], formato=saida, redim_modo='pct', percentual=50, borda=10)
    assert r.status_code == 200, r.get_json()
    assert r.headers['X-Quadros'] == '4'
    img = abrir(r)
    assert getattr(img, 'n_frames', 1) == 4
    assert img.size == (36, 26)    # (60+12)x(40+12) e depois 50%


def test_animacao_duracoes(enviar):
    img = abrir(enviar([(_animado(), 'a.gif')], formato='GIF'))
    assert [q.info['duration'] for q in ImageSequence.Iterator(img)] == [100, 110, 120, 130]


def test_animacao_em_formato_estatico_avisa(enviar):
    r = enviar([(_animado(), 'a.gif')], formato='JPEG')
    assert r.status_code == 200
    assert r.headers['X-Animacao'] == '1'
    assert 'X-Quadros' not in r.headers


def test_webp_animado_de_entrada(enviar):
    r = enviar([(_animado('WEBP'), 'a.webp')], formato='WEBP')
    assert getattr(abrir(r), 'n_frames', 1) == 4


def test_animacao_com_alvo_de_tamanho(enviar):
    r = enviar([(_animado(size=(200, 150)), 'a.gif')], formato='WEBP', alvo_kb=5)
    assert r.status_code == 200 and len(r.data) <= 5 * 1024


# ---------------------------------------------------------------- formatos

@pytest.mark.parametrize('formato,ext,mime', [('GIF', 'gif', 'image/gif'), ('TIFF', 'tiff', 'image/tiff')])
def test_saida_gif_e_tiff(enviar, formato, ext, mime):
    r = enviar([(gerar(mode='RGBA'), 'a.png')], formato=formato, nomes='saida')
    assert r.status_code == 200, r.get_json()
    assert r.mimetype == mime
    assert f'saida.{ext}' in r.headers['Content-Disposition']
    assert abrir(r).size == (120, 80)
