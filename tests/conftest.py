import io

import pytest
from PIL import Image

from revela import create_app


@pytest.fixture
def client():
    return create_app(TESTING=True).test_client()


def gerar(fmt='PNG', size=(120, 80), mode='RGB', **save_kw):
    cor = (200, 50, 50, 128) if mode == 'RGBA' else (200, 50, 50)
    img = Image.new(mode, size, cor)
    # um pouco de detalhe para a compressão ter o que fazer
    for x in range(0, size[0], 7):
        for y in range(0, size[1], 5):
            img.putpixel((x, y), (x % 255, y % 255, (x * y) % 255) + ((255,) if mode == 'RGBA' else ()))
    buf = io.BytesIO()
    img.save(buf, fmt, **save_kw)
    buf.seek(0)
    return buf


@pytest.fixture
def enviar(client):
    """enviar(arquivos=[(buf, nome)], **opcoes) -> response"""
    def _enviar(arquivos=None, **opcoes):
        arquivos = arquivos or [(gerar(), 'teste.png')]
        data = {'imagens': arquivos, **{k: v if isinstance(v, list) else str(v) for k, v in opcoes.items()}}
        return client.post('/processar', data=data, content_type='multipart/form-data')
    return _enviar


def abrir(resp):
    return Image.open(io.BytesIO(resp.data))
