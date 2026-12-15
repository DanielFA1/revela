import io

import pytest
from conftest import abrir, gerar

from revela import ia


def test_upscale_classico(enviar):
    r = enviar(escala=3, metodo='classico')
    assert abrir(r).size == (360, 240)
    assert r.headers['X-Metodo'] == 'classico'


def test_corte_e_redimensionar(enviar):
    r = enviar([(gerar(size=(640, 480)), 'a.png')], proporcao='16:9', redim_modo='px', largura=320)
    assert abrir(r).size == (320, 180)


def test_redimensionar_caixa(enviar):
    # com largura e altura, cabe dentro da caixa mantendo proporção
    r = enviar(redim_modo='px', largura=60, altura=60)
    assert abrir(r).size == (60, 40)


def test_percentual_e_rotacao(enviar):
    r = enviar(redim_modo='pct', percentual=50, rotacao=90, espelhar_h=1)
    assert abrir(r).size == (40, 60)


def test_corte_manual(enviar):
    # metade direita de 640x480, depois girada: vira 480x320
    r = enviar([(gerar(size=(640, 480)), 'a.png')], corte='0.5,0,0.5,1', rotacao=90)
    assert abrir(r).size == (480, 320)


def test_corte_manual_vence_proporcao(enviar):
    r = enviar([(gerar(size=(640, 480)), 'a.png')], corte='0.25,0.25,0.5,0.5', proporcao='16:9')
    assert abrir(r).size == (320, 240)


def test_corte_por_arquivo(enviar):
    import zipfile

    from PIL import Image
    r = enviar([(gerar(size=(100, 100)), 'a.png'), (gerar(size=(100, 100)), 'b.png')],
               cortes=['0,0,0.5,0.5', ''])
    zf = zipfile.ZipFile(io.BytesIO(r.data))
    tamanhos = {n: Image.open(zf.open(n)).size for n in zf.namelist()}
    assert tamanhos == {'a.png': (50, 50), 'b.png': (100, 100)}


@pytest.mark.parametrize('corte', ['abc', '0,0,1', '0.5,0,0.6,1', '-1,0,1,1', '0,0,0,1'])
def test_corte_invalido(enviar, corte):
    r = enviar(corte=corte)
    assert r.status_code == 400
    assert r.get_json()['codigo'] == 'corte_invalido'


def test_ajustes(enviar):
    r = enviar(formato='PNG', saturacao=0)
    px = abrir(r).convert('RGB').getpixel((1, 1))
    assert px[0] == px[1] == px[2]  # sem saturação = cinza


@pytest.mark.parametrize('formato', ['JPEG', 'WEBP', 'AVIF'])
def test_comprimir_ate_tamanho(enviar, formato):
    grande = gerar(size=(600, 400))
    r = enviar([(grande, 'a.png')], formato=formato, alvo_kb=8)
    assert r.status_code == 200, r.get_json()
    assert len(r.data) <= 8 * 1024


def test_alvo_em_bmp_da_erro_claro(enviar):
    # BMP não tem compressão: não dá para chegar no alvo (a interface nem oferece a opção)
    r = enviar(formato='BMP', alvo_kb=1)
    assert r.status_code == 400


# ------------------------------------------------------------ IA (lentos, opcionais)

def _precisa(disponivel, baixado):
    if not disponivel:
        pytest.skip('biblioteca de IA não instalada')
    if not baixado:
        pytest.skip('modelo não baixado (evita download no teste)')


@pytest.mark.ia
def test_realesrgan(enviar):
    s = ia.status()['realesrgan']
    _precisa(s['disponivel'], s['baixado'])
    r = enviar(escala=2, metodo='realesrgan')
    assert abrir(r).size == (240, 160) and r.headers['X-Metodo'] == 'realesrgan'


@pytest.mark.ia
def test_fsrcnn(enviar):
    s = ia.status()['fsrcnn']
    _precisa(s['disponivel'], s['baixado'])
    assert enviar(escala=2, metodo='fsrcnn').headers['X-Metodo'] == 'fsrcnn'


@pytest.mark.ia
def test_remover_fundo(enviar):
    s = ia.status()['fundo']
    _precisa(s['disponivel'], s['baixado'])
    assert abrir(enviar(remover_fundo=1, formato='PNG')).mode == 'RGBA'


@pytest.mark.ia
def test_rostos_sem_rosto_nao_quebra(enviar):
    s = ia.status()['rostos']
    _precisa(s['disponivel'], s['baixado'])
    r = enviar(rostos=1)
    assert r.headers['X-Rostos'] == '0'


@pytest.mark.ia
def test_rostos_foto_real(enviar):
    s = ia.status()['rostos']
    _precisa(s['disponivel'], s['baixado'])
    data = pytest.importorskip('skimage.data')
    from PIL import Image
    buf = io.BytesIO()
    Image.fromarray(data.astronaut()).save(buf, 'PNG')  # foto da NASA, domínio público
    buf.seek(0)
    assert enviar([(buf, 'astro.png')], rostos=1).headers['X-Rostos'] == '1'


def test_dispositivo_cpu_forcado(monkeypatch):
    from dataclasses import replace

    from revela.ia import dispositivo
    monkeypatch.setattr(dispositivo, 'config', replace(dispositivo.config, device='cpu'))
    dispositivo.torch_device.cache_clear()
    dispositivo.onnx_providers.cache_clear()
    try:
        assert dispositivo.torch_device()[1] == 'CPU'
        assert dispositivo.onnx_providers() == ['CPUExecutionProvider']
        assert dispositivo.status()['gpu'] is False
    finally:
        dispositivo.torch_device.cache_clear()
        dispositivo.onnx_providers.cache_clear()


def test_borda_em_volta_colorida(enviar):
    # 120x80, borda de 10% do maior lado = 12 px em cada lado
    img = abrir(enviar(borda=10, borda_cor='#00ff00', formato='PNG')).convert('RGB')
    assert img.size == (144, 104)
    assert img.getpixel((0, 0)) == (0, 255, 0)
    assert img.getpixel((143, 103)) == (0, 255, 0)
    assert img.getpixel((13, 13)) != (0, 255, 0)


def test_borda_laterais_transparente(enviar):
    img = abrir(enviar(borda=25, borda_lados='laterais', borda_cor='', formato='PNG'))
    assert img.size == (180, 80) and img.mode == 'RGBA'
    assert img.getpixel((0, 40))[3] == 0
    assert img.getpixel((90, 40))[3] == 255


def test_borda_topo_base_entra_no_redimensionamento(enviar):
    # 120x(80+2*12)=120x104, depois cabe em 60 de largura
    assert abrir(enviar(borda=10, borda_lados='vertical', redim_modo='px', largura=60)).size == (60, 52)


def test_borda_invalida(enviar):
    assert enviar(borda=10, borda_cor='#zzzzzz').status_code == 400
    assert enviar(borda=10, borda_lados='diagonal').status_code == 400


def test_borda_auto_camufla_com_o_fundo(enviar):
    # padrão: a borda pega a cor da beirada (o fundo vermelho da imagem de teste)
    img = abrir(enviar(borda=10, formato='PNG')).convert('RGB')
    assert img.size == (144, 104)
    assert img.getpixel((0, 0)) == (200, 50, 50)
    assert img.getpixel((143, 103)) == (200, 50, 50)


def test_borda_auto_olha_so_os_lados_da_borda():
    from PIL import Image

    from revela.pipeline import cor_da_beirada
    img = Image.new('RGB', (100, 100), (255, 255, 255))
    img.paste((0, 0, 255), (0, 0, 100, 5))       # faixa azul só no topo
    assert cor_da_beirada(img, 'laterais') == (255, 255, 255)
    img.paste((0, 0, 255), (0, 95, 100, 100))    # e na base: topo e base ficam azuis
    assert cor_da_beirada(img, 'vertical') == (0, 0, 255)


def test_borda_auto_transparente_se_a_beirada_for(enviar):
    from PIL import Image
    base = Image.new('RGBA', (100, 60), (0, 0, 0, 0))
    base.paste((10, 200, 10, 255), (30, 10, 70, 50))
    buf = io.BytesIO()
    base.save(buf, 'PNG')
    buf.seek(0)
    img = abrir(enviar([(buf, 'a.png')], borda=10, formato='PNG'))
    assert img.size == (120, 80) and img.getpixel((0, 0))[3] == 0
