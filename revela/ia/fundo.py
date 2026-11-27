"""Remoção de fundo com rembg (modelo ISNet)."""
import os

from PIL import ImageChops

from . import modelos as m

# precisa ser definido antes de importar o rembg
os.environ.setdefault('U2NET_HOME', str(m.REMBG_DIR))

DISPONIVEL = m.tem_modulo('rembg', 'onnxruntime')


def baixado():
    return (m.REMBG_DIR / 'models' / m.REMBG_MODELO / f'{m.REMBG_MODELO}.onnx').exists()


def remover(img):
    from rembg import new_session, remove

    from .dispositivo import onnx_providers

    sessao = m.carregar('rembg', lambda: new_session(m.REMBG_MODELO, providers=onnx_providers()))
    with m.locks['rembg']:
        res = remove(img.convert('RGB'), session=sessao, post_process_mask=True)
    if img.mode == 'RGBA':  # mantém a transparência que já existia
        res.putalpha(ImageChops.multiply(res.getchannel('A'), img.getchannel('A')))
    return res
