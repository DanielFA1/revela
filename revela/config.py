"""Configuração via variáveis de ambiente (todas opcionais)."""
import os
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
# no executável (PyInstaller) a pasta do programa pode ser temporária/só leitura:
# os modelos vão para a pasta de dados do usuário
EXECUTAVEL = getattr(sys, 'frozen', False)


def _pasta_modelos():
    if not EXECUTAVEL:
        return RAIZ / 'models'
    base = os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share'
    return Path(base) / 'Revela' / 'models'


def _int(nome, padrao):
    try:
        return int(os.environ.get(nome, padrao))
    except ValueError:
        return padrao


@dataclass(frozen=True)
class Config:
    host: str = os.environ.get('REVELA_HOST', '127.0.0.1')
    port: int = _int('REVELA_PORT', 5000)
    # onde os modelos de IA ficam salvos
    models_dir: Path = Path(os.environ.get('REVELA_MODELS_DIR', _pasta_modelos()))
    # tamanho máximo de um envio (todas as imagens juntas)
    max_upload_mb: int = _int('REVELA_MAX_UPLOAD_MB', 500)
    # limite de pixels da imagem de ENTRADA (protege contra "bombas de descompressão")
    max_entrada_mp: int = _int('REVELA_MAX_ENTRADA_MP', 100)
    # limite de pixels da imagem de SAÍDA (upscale/redimensionar)
    max_saida_mp: int = _int('REVELA_MAX_SAIDA_MP', 64)
    # onde a IA roda: auto, cpu, cuda, mps, directml
    device: str = os.environ.get('REVELA_DEVICE', 'auto').lower()
    # fila: quantas imagens processar ao mesmo tempo, quantas aceitar esperando
    # e por quantos minutos guardar um resultado não baixado (em memória)
    workers: int = max(1, _int('REVELA_WORKERS', 2))
    fila_max: int = max(1, _int('REVELA_FILA_MAX', 200))
    resultado_min: int = max(1, _int('REVELA_RESULTADO_MIN', 15))


config = Config()
