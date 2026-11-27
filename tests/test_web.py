import io
import zipfile

import pytest
from conftest import abrir, gerar
from PIL import Image


def test_pagina_inicial(client):
    r = client.get('/')
    assert r.status_code == 200
    assert b'Revela' in r.data
    # nada de recursos externos: a promessa é "nada sai da máquina"
    assert b'fonts.googleapis.com' not in r.data


def test_status(client):
    j = client.get('/status').get_json()
    assert set(j['ia']) == {'executavel', 'dispositivo', 'realesrgan', 'fsrcnn', 'rostos', 'fundo'}
    assert set(j['fila']) == {'workers', 'aguardando', 'processando', 'prontas'}


def test_pwa(client):
    sw = client.get('/sw.js')
    assert sw.status_code == 200
    assert b"startsWith('/tarefas')" in sw.data  # resultados nunca vão para o cache do service worker
    assert client.get('/manifest.webmanifest').get_json()['short_name'] == 'Revela'


def test_cabecalhos_de_seguranca(client):
    r = client.get('/')
    assert r.headers['X-Content-Type-Options'] == 'nosniff'


@pytest.mark.parametrize('formato,ext,mime', [
    ('PNG', 'png', 'image/png'),
    ('JPEG', 'jpg', 'image/jpeg'),
    ('WEBP', 'webp', 'image/webp'),
    ('AVIF', 'avif', 'image/avif'),
    ('BMP', 'bmp', 'image/bmp'),
    ('ICO', 'ico', 'image/x-icon'),
])
def test_conversao(enviar, formato, ext, mime):
    r = enviar(formato=formato, nomes='saida')
    assert r.status_code == 200, r.get_json()
    assert r.mimetype == mime
    assert f'saida.{ext}' in r.headers['Content-Disposition']


def test_resultado_nao_vai_para_cache(enviar):
    assert enviar().headers['Cache-Control'] == 'no-store'


def test_transparencia_vira_branco_no_jpg(enviar):
    r = enviar([(gerar(mode='RGBA'), 'a.png')], formato='JPEG')
    assert abrir(r).mode == 'RGB'


def test_original_mantem_formato(enviar):
    r = enviar([(gerar('WEBP'), 'a.webp')], formato='ORIGINAL')
    assert r.mimetype == 'image/webp'


def test_lote_vira_zip_sem_sobrescrever(enviar):
    r = enviar([(gerar(), 'a.png'), (gerar(), 'b.png')], formato='PNG', nomes=['x', 'x'])
    assert r.mimetype == 'application/zip'
    assert sorted(zipfile.ZipFile(io.BytesIO(r.data)).namelist()) == ['x.png', 'x_2.png']


def test_nome_nao_escapa_de_pasta(enviar):
    r = enviar([(gerar(), 'a.png'), (gerar(), 'b.png')], formato='PNG', nomes=['../../etc/x', 'ok'])
    assert sorted(zipfile.ZipFile(io.BytesIO(r.data)).namelist()) == ['ok.png', 'x.png']


def test_pdf_junta_paginas(enviar):
    r = enviar([(gerar(), 'a.png'), (gerar(), 'b.png')], formato='PDF')
    assert r.mimetype == 'application/pdf'
    assert r.data.startswith(b'%PDF')


def test_heic_entra(enviar):
    pytest.importorskip('pillow_heif')
    r = enviar([(gerar('HEIF'), 'foto.heic')], formato='JPEG')
    assert r.status_code == 200


def test_miniatura(client):
    r = client.post('/miniatura', data={'imagem': (gerar(size=(2000, 1000)), 'x.png')},
                    content_type='multipart/form-data')
    assert r.mimetype == 'image/jpeg'
    assert r.headers['X-Dimensoes'] == '1024x512'


# ------------------------------------------------------------ erros

def test_sem_arquivo(client):
    r = client.post('/processar', data={}, content_type='multipart/form-data')
    assert r.status_code == 400 and 'erro' in r.get_json()


def test_arquivo_invalido(enviar):
    r = enviar([(io.BytesIO(b'nao sou imagem'), 'x.png')])
    assert r.status_code == 400


def test_formato_invalido(enviar):
    assert enviar(formato='EXE').status_code == 400


def test_limite_de_saida(enviar):
    r = enviar([(gerar(size=(5000, 4000)), 'g.png')], escala=4, metodo='classico')
    assert r.status_code == 400
    assert 'limite' in r.get_json()['erro']


def test_limite_de_entrada(enviar, monkeypatch):
    from dataclasses import replace

    from revela import pipeline
    monkeypatch.setattr(pipeline, 'config', replace(pipeline.config, max_entrada_mp=0))  # tudo passa do limite
    r = enviar()
    assert r.status_code == 400


def test_exif_removido_e_mantido(enviar):
    exif = Image.Exif()
    exif[0x010F] = 'CameraX'      # fabricante
    exif[0x0112] = 6              # orientação: girada
    sem = abrir(enviar([(gerar('JPEG', exif=exif), 'a.jpg')], formato='JPEG'))
    assert dict(sem.getexif()) == {}
    com = abrir(enviar([(gerar('JPEG', exif=exif), 'a.jpg')], formato='JPEG', remover_metadados=0))
    assert com.getexif()[0x010F] == 'CameraX'
    assert com.getexif()[0x0112] == 1  # rotação já aplicada nos pixels; não gira duas vezes


# ------------------------------------------------------------ idiomas

@pytest.mark.parametrize('idioma,trecho', [('pt-BR', 'Formato inválido'), ('en-US,en;q=0.9', 'Invalid format'),
                                           ('es', 'Formato no válido'), ('fr', 'Formato inválido')])
def test_erro_no_idioma_pedido(client, idioma, trecho):
    r = client.post('/processar', data={'imagens': (gerar(), 'a.png'), 'formato': 'EXE'},
                    content_type='multipart/form-data', headers={'Accept-Language': idioma})
    assert r.status_code == 400
    assert trecho in r.get_json()['erro']
    assert r.get_json()['codigo'] == 'formato_invalido'


def test_traducoes_completas():
    from revela.i18n import IDIOMAS, MSG
    for chave, textos in MSG.items():
        assert set(textos) == set(IDIOMAS), chave


def test_traducoes_da_interface_completas():
    """Toda chave de i18n.js existe nos 3 idiomas, e todo data-i18n do HTML tem tradução."""
    import re
    from pathlib import Path

    raiz = Path(__file__).parent.parent / 'revela'
    js = (raiz / 'static' / 'js' / 'i18n.js').read_text(encoding='utf-8')
    blocos = re.split(r'^  (pt|en|es): \{$', js, flags=re.M)
    chaves = {blocos[i]: set(re.findall(r"^    '([\w.]+)':", blocos[i + 1], re.M)) for i in range(1, len(blocos), 2)}
    assert set(chaves) == {'pt', 'en', 'es'}
    assert chaves['pt'] == chaves['en'] == chaves['es']

    html = (raiz / 'templates' / 'index.html').read_text(encoding='utf-8')
    usadas = set(re.findall(r'data-i18n(?:-html|-title|-aria|-ph)?="([\w.]+)"', html))
    usadas |= {f'feat.{i}.{x}' for i in range(1, 6) for x in 'td'}
    assert usadas <= chaves['pt'], usadas - chaves['pt']
