"""Escolhe onde a IA roda: GPU NVIDIA (CUDA), Apple (MPS), DirectML (AMD/Intel no Windows) ou CPU.

REVELA_DEVICE=auto (padrão) usa a melhor disponível; cpu/cuda/mps/directml força uma.
"""
import functools
import logging

from ..config import config
from . import modelos as m

log = logging.getLogger(__name__)


@functools.cache
def torch_device():
    """(device do torch, nome legível, usa fp16)."""
    if not m.tem_modulo('torch'):
        return None, 'CPU', False
    try:
        import torch
    except Exception:  # torch instalado mas quebrado: o resto do app continua funcionando
        log.exception('PyTorch não carregou; a IA com torch fica indisponível')
        return None, 'CPU', False

    pedido = config.device
    if pedido in ('auto', 'cuda') and torch.cuda.is_available():
        nome = torch.cuda.get_device_name(0)
        return torch.device('cuda'), f'CUDA · {nome}', True
    if pedido in ('auto', 'mps') and getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available():
        return torch.device('mps'), 'Apple MPS', False
    if pedido in ('auto', 'directml') and m.tem_modulo('torch_directml'):
        try:
            import torch_directml
            return torch_directml.device(), f'DirectML · {torch_directml.device_name(0)}', False
        except Exception:
            log.exception('DirectML indisponível')
    if pedido not in ('auto', 'cpu'):
        log.warning('REVELA_DEVICE=%s não está disponível; usando CPU.', pedido)
    return torch.device('cpu'), 'CPU', False


@functools.cache
def onnx_providers():
    """Providers do ONNX Runtime (remover fundo), na ordem de preferência."""
    if not m.tem_modulo('onnxruntime'):
        return ['CPUExecutionProvider']
    import onnxruntime as ort

    disponiveis = ort.get_available_providers()
    if config.device == 'cpu':
        return ['CPUExecutionProvider']
    preferidos = {
        'auto': ['CUDAExecutionProvider', 'DmlExecutionProvider', 'CoreMLExecutionProvider'],
        'cuda': ['CUDAExecutionProvider'],
        'directml': ['DmlExecutionProvider'],
        'mps': ['CoreMLExecutionProvider'],
    }.get(config.device, [])
    return [p for p in preferidos if p in disponiveis] + ['CPUExecutionProvider']


def status():
    _, nome, _ = torch_device()
    onnx = onnx_providers()[0].replace('ExecutionProvider', '')
    return {'torch': nome, 'onnx': 'CPU' if onnx == 'CPU' else onnx, 'gpu': nome != 'CPU' or onnx != 'CPU'}
