# -*- mode: python ; coding: utf-8 -*-
"""Gera o executável do Revela.

    pip install . pyinstaller                 # versão leve (conversão, edição, corte)
    pyinstaller packaging/revela.spec

    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
    pip install . spandrel "opencv-contrib-python-headless>=4.8,<5" rembg onnxruntime pyinstaller
    set REVELA_BUILD=ia && pyinstaller packaging/revela.spec   # + Real-ESRGAN, FSRCNN, rostos e fundo (CPU)

Saída em dist/: Revela.exe (leve, arquivo único) ou dist/Revela-IA/ (pasta, por causa
do tamanho do PyTorch). Os modelos de IA são baixados no primeiro uso para
%LOCALAPPDATA%\\Revela\\models.
"""
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules, copy_metadata

RAIZ = Path(SPECPATH).parent
IA = os.environ.get('REVELA_BUILD', 'lite') == 'ia'
NOME = 'Revela-IA' if IA else 'Revela'

datas = [
    (str(RAIZ / 'revela' / 'templates'), 'revela/templates'),
    (str(RAIZ / 'revela' / 'static'), 'revela/static'),
]
binaries = []
hiddenimports = collect_submodules('revela') + ['waitress', 'pillow_heif']
excludes = ['tkinter', 'pytest', 'IPython', 'matplotlib']  # não excluir unittest/pydoc: o torch usa

if IA:
    # spandrel registra as arquiteturas dinamicamente; o PyInstaller não acha sozinho
    hiddenimports += collect_submodules('spandrel')
    datas += collect_data_files('spandrel')
    # o torchvision novo chama a extensão de _C_stable.pyd e o hook do PyInstaller não a pega:
    # sem ela, "operator torchvision::nms does not exist"
    import torchvision
    pasta_tv = Path(torchvision.__file__).parent
    binaries += [(str(f), 'torchvision') for f in [*pasta_tv.glob('*.pyd'), *pasta_tv.glob('*.dll')]]
    # remoção de fundo: rembg escolhe a sessão (modelo) por nome e o ONNX Runtime traz DLLs próprias.
    # O pymatting (importado pelo rembg) usa numba; no executável o JIT fica desligado (ia/fundo.py)
    hiddenimports += collect_submodules('rembg') + collect_submodules('onnxruntime')
    datas += collect_data_files('rembg') + collect_data_files('pymatting')
    binaries += collect_dynamic_libs('onnxruntime')
    # o pymatting lê a própria versão (importlib.metadata) ao ser importado
    datas += copy_metadata('pymatting') + copy_metadata('rembg')
else:
    # a versão leve não leva IA nenhuma, mesmo que esteja instalada na máquina do build
    excludes += ['unittest', 'pydoc', 'torch', 'torchvision', 'spandrel', 'cv2', 'rembg', 'onnxruntime', 'numpy', 'scipy']

a = Analysis(
    [str(RAIZ / 'packaging' / 'entrada.py')],
    pathex=[str(RAIZ)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe_kw = dict(
    name=NOME,
    icon=str(RAIZ / 'packaging' / 'revela.ico'),
    console=True,        # a janela mostra o endereço e fechar = sair
    upx=False,           # UPX costuma disparar falso positivo de antivírus
    version=None,
)

if IA:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **exe_kw)
    coll = COLLECT(exe, a.binaries, a.datas, name=NOME, upx=False)
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], runtime_tmpdir=None, **exe_kw)
