"""Upscale: Real-ESRGAN (torch), FSRCNN (OpenCV) ou Lanczos (Pillow)."""
import logging

from PIL import Image

from ..config import config
from ..i18n import Erro
from ..progresso import Cancelado, reportar
from . import modelos as m
from .util import juntar_alpha, nitidez, normalizar_modo, separar_alpha

log = logging.getLogger(__name__)


def _tem_opencv_sr():
    if not m.tem_modulo('cv2'):
        return False
    import cv2
    # a série 5.x não lê mais os modelos TensorFlow (.pb)
    return hasattr(cv2, 'dnn_superres') and int(cv2.__version__.split('.')[0]) < 5


DISPONIVEL = {
    'realesrgan': m.tem_modulo('torch', 'spandrel'),
    'fsrcnn': _tem_opencv_sr(),
    'classico': True,
}
NOME = {'realesrgan': 'Real-ESRGAN', 'fsrcnn': 'FSRCNN', 'classico': 'Lanczos'}


def classico(img, escala):
    w, h = img.size
    return img.resize((w * escala, h * escala), Image.LANCZOS)


def fsrcnn(img, escala):
    import cv2
    import numpy as np

    def fabrica():
        sr = cv2.dnn_superres.DnnSuperResImpl_create()
        sr.readModel(str(m.baixar(f'fsrcnn{escala}')))
        sr.setModel('fsrcnn', escala)
        return sr

    sr = m.carregar(f'fsrcnn{escala}', fabrica)
    rgb, alpha = separar_alpha(img)
    bgr = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)
    with m.locks['fsrcnn']:
        out = sr.upsample(bgr)
    return juntar_alpha(Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)), alpha)


def realesrgan(img, escala, tile=None, pad=16):
    """Real-ESRGAN (x4 nativo), processado em blocos para economizar memória (CPU ou GPU)."""
    import numpy as np
    import torch

    desc = m.torch_model('realesrgan')
    s = desc.scale
    device, dtype = desc.device, desc.dtype
    tile = tile or (512 if device.type != 'cpu' else 384)
    rgb, alpha = separar_alpha(img)
    arr = torch.from_numpy(np.asarray(rgb, dtype=np.float32) / 255.0).permute(2, 0, 1)[None]
    _, _, h, w = arr.shape
    out = torch.zeros((1, 3, h * s, w * s))
    blocos = [(y, x) for y in range(0, h, tile) for x in range(0, w, tile)]

    with m.locks['realesrgan'], torch.inference_mode():
        for i, (y, x) in enumerate(blocos):
            reportar('upscale', i / len(blocos))  # também é onde o cancelamento é checado
            y0, y1 = max(y - pad, 0), min(y + tile + pad, h)
            x0, x1 = max(x - pad, 0), min(x + tile + pad, w)
            res = desc.model(arr[:, :, y0:y1, x0:x1].to(device, dtype)).float().cpu()
            ty, tx = (y - y0) * s, (x - x0) * s
            th, tw = (min(y + tile, h) - y) * s, (min(x + tile, w) - x) * s
            out[:, :, y * s:y * s + th, x * s:x * s + tw] = res[:, :, ty:ty + th, tx:tx + tw]

    res = out[0].clamp(0, 1).permute(1, 2, 0).numpy()
    res = Image.fromarray((res * 255).round().astype('uint8'))
    if escala != s:
        res = res.resize((w * escala, h * escala), Image.LANCZOS)
    return juntar_alpha(res, alpha)


_FUNCOES = {'realesrgan': realesrgan, 'fsrcnn': fsrcnn, 'classico': classico}
# redes neurais já entregam bordas definidas; o clássico precisa de mais nitidez
_FATOR_NITIDEZ = {'realesrgan': 0.3, 'fsrcnn': 0.6, 'classico': 1.0}


def upscale(img, escala, metodo='realesrgan', forca_nitidez=0.4):
    """Retorna (imagem, metodo_usado). Se o método falhar, tenta o próximo."""
    img = normalizar_modo(img)
    w, h = img.size
    if (w * escala) * (h * escala) / 1e6 > config.max_saida_mp:
        raise Erro('limite_saida', w=w * escala, h=h * escala, limite=config.max_saida_mp)

    ordem = [metodo] + [x for x in _FUNCOES if x != metodo]
    for nome in ordem:
        if not DISPONIVEL.get(nome):
            continue
        try:
            res = _FUNCOES[nome](img, escala)
            return nitidez(res, forca_nitidez * _FATOR_NITIDEZ[nome]), nome
        except Cancelado:
            raise
        except Exception:
            log.exception('Upscale "%s" falhou; tentando o próximo', nome)
    e = Erro('upscale_falhou')
    e.status = 500
    raise e
