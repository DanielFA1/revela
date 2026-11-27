"""Registro, download (com verificação SHA-256) e cache dos modelos de IA."""
import hashlib
import importlib.util
import logging
import threading
import urllib.request
from dataclasses import dataclass

from ..config import config
from ..i18n import Erro

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Modelo:
    arquivo: str
    url: str
    sha256: str
    mb: float


# Licenças de cada modelo: veja docs/MODELOS.md
MODELOS = {
    'fsrcnn2': Modelo('FSRCNN_x2.pb', 'https://raw.githubusercontent.com/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x2.pb',
                      '366b33f0084c7b3f2bf6724f0a2c77bca94fcec9d7b6d72389d330073b380d5c', 0.04),
    'fsrcnn3': Modelo('FSRCNN_x3.pb', 'https://raw.githubusercontent.com/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x3.pb',
                      'efd38655a815908c6c8954db6052f128e76a735f1de657894c477d0dc0b64481', 0.04),
    'fsrcnn4': Modelo('FSRCNN_x4.pb', 'https://raw.githubusercontent.com/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x4.pb',
                      '5c68d18db561aed8ead4ffedf1b897ea615baaf60ebf6c35f8e641f8fa4a21bf', 0.04),
    'realesrgan': Modelo('realesr-general-x4v3.pth',
                         'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth',
                         '8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292', 4.9),
    'gfpgan': Modelo('GFPGANv1.4.pth', 'https://github.com/TencentARC/GFPGAN/releases/download/v1.3.0/GFPGANv1.4.pth',
                     'e2cd4703ab14f4d01fd1383a8a8b266f9a5833dacee8e6a79d3bf21a1b6be5ad', 348),
    'yunet': Modelo('face_detection_yunet_2023mar.onnx',
                    'https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx',
                    '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4', 0.2),
}

# rembg baixa e confere (MD5) o próprio modelo; só dizemos onde guardar
REMBG_MODELO = 'isnet-general-use'
REMBG_MB = 179
REMBG_DIR = config.models_dir / 'rembg'


class ModeloCorrompido(Erro):
    status = 502


def tem_modulo(*mods):
    return all(importlib.util.find_spec(m) is not None for m in mods)


def caminho(chave):
    return config.models_dir / MODELOS[chave].arquivo


def baixado(*chaves):
    return all(caminho(c).exists() for c in chaves)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for bloco in iter(lambda: f.read(1 << 20), b''):
            h.update(bloco)
    return h.hexdigest()


_lock_download = threading.Lock()


def baixar(chave):
    """Garante o modelo no disco e devolve o caminho. Confere o SHA-256 antes de usar."""
    m = MODELOS[chave]
    destino = caminho(chave)
    with _lock_download:
        if destino.exists():
            return destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_suffix(destino.suffix + '.part')
        log.info('Baixando %s (~%s MB)…', m.arquivo, m.mb)
        try:
            urllib.request.urlretrieve(m.url, tmp)
            obtido = _sha256(tmp)
            if obtido != m.sha256:
                log.error('%s: SHA-256 esperado %s, veio %s', m.arquivo, m.sha256, obtido)
                raise ModeloCorrompido('modelo_corrompido', arquivo=m.arquivo)
            tmp.replace(destino)
        finally:
            tmp.unlink(missing_ok=True)
    return destino


# ---- cache de modelos carregados e locks de inferência

_lock_cache = threading.Lock()
_cache = {}
locks = {k: threading.Lock() for k in ('realesrgan', 'gfpgan', 'rembg', 'fsrcnn')}


def carregar(chave, fabrica):
    with _lock_cache:
        if chave not in _cache:
            _cache[chave] = fabrica()
        return _cache[chave]


def torch_model(chave):
    def fabrica():
        import spandrel
        import torch

        from .dispositivo import torch_device

        desc = spandrel.ModelLoader().load_from_file(str(baixar(chave)))  # unpickle restrito
        device, nome, fp16 = torch_device()
        desc.to(device)
        if fp16 and desc.supports_half:
            desc.half()
        desc.eval()
        torch.set_grad_enabled(False)
        log.info('%s carregado em %s%s', chave, nome, ' (fp16)' if fp16 and desc.supports_half else '')
        return desc
    return carregar(chave, fabrica)
