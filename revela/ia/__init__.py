"""Recursos de IA. Todos opcionais: se a biblioteca faltar, o recurso aparece
desativado na interface e o resto do app continua funcionando.

    pip install -e ".[ia]"
"""
from ..config import EXECUTAVEL
from . import dispositivo, fundo, modelos, rostos, upscale
from .util import nitidez, normalizar_modo

__all__ = ['fundo', 'rostos', 'upscale', 'status', 'nitidez', 'normalizar_modo']


def status():
    """O que está disponível/baixado, para a interface mostrar."""
    b = modelos.baixado
    return {
        'executavel': EXECUTAVEL,  # no .exe a IA que falta não se instala com pip
        'dispositivo': dispositivo.status(),
        'realesrgan': {'disponivel': upscale.DISPONIVEL['realesrgan'], 'baixado': b('realesrgan'), 'mb': 5,
                       'instalar': 'torch spandrel'},
        'fsrcnn': {'disponivel': upscale.DISPONIVEL['fsrcnn'], 'baixado': b('fsrcnn2', 'fsrcnn3', 'fsrcnn4'), 'mb': 1,
                   'instalar': '"opencv-contrib-python-headless<5"'},
        'rostos': {'disponivel': rostos.DISPONIVEL, 'baixado': b('gfpgan', 'yunet'), 'mb': 350,
                   'instalar': 'torch spandrel "opencv-contrib-python-headless<5"'},
        'fundo': {'disponivel': fundo.DISPONIVEL, 'baixado': fundo.baixado(), 'mb': modelos.REMBG_MB,
                  'instalar': 'rembg onnxruntime'},
    }
