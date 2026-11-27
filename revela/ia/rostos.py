"""Restauração de rostos: detecta com YuNet (OpenCV), restaura com GFPGAN 1.4 e cola de volta."""
from PIL import Image

from ..progresso import reportar
from . import modelos as m
from .util import juntar_alpha, normalizar_modo, separar_alpha

DISPONIVEL = m.tem_modulo('torch', 'spandrel', 'cv2')

# posição dos 5 pontos (olho esq., olho dir., nariz, boca esq., boca dir.) num rosto 512×512 do FFHQ
_TEMPLATE_512 = [[192.98138, 239.94708], [318.90277, 240.1936], [256.63416, 314.01935],
                 [201.26117, 371.41043], [313.08905, 371.15118]]


def _mascara():
    """Elipse suave cobrindo o rosto no espaço 512×512 — evita a 'caixa' em volta."""
    import cv2
    import numpy as np

    def fabrica():
        mask = np.zeros((512, 512), np.float32)
        cv2.ellipse(mask, (256, 285), (165, 205), 0, 0, 360, 1.0, -1)
        return cv2.GaussianBlur(mask, (0, 0), 28)
    return m.carregar('mascara_rosto', fabrica)


def detectar(bgr):
    """Lista de arrays 5×2 com os pontos de cada rosto, na ordem do template."""
    import cv2
    import numpy as np

    det = m.carregar('yunet', lambda: cv2.FaceDetectorYN.create(str(m.baixar('yunet')), '', (320, 320), 0.7))
    h, w = bgr.shape[:2]
    f = min(1.0, 1280 / max(h, w))  # detecta numa versão menor; é mais rápido
    small = cv2.resize(bgr, (round(w * f), round(h * f))) if f < 1 else bgr
    with m.locks['gfpgan']:
        det.setInputSize((small.shape[1], small.shape[0]))
        _, faces = det.detect(small)
    if faces is None:
        return []
    rostos = []
    for face in faces:
        p = np.array(face[4:14], dtype=np.float32).reshape(5, 2) / f
        # garante a ordem do template: pontos da esquerda da imagem primeiro
        olhos = p[[0, 1]][np.argsort(p[[0, 1], 0])]
        boca = p[[3, 4]][np.argsort(p[[3, 4], 0])]
        rostos.append(np.vstack([olhos, p[2:3], boca]))
    return rostos


def restaurar(img, intensidade=0.8):
    """Retorna (imagem, quantidade_de_rostos)."""
    import cv2
    import numpy as np
    import torch

    img = normalizar_modo(img)
    rgb, alpha = separar_alpha(img)
    base = np.asarray(rgb).astype(np.float32)
    pontos = detectar(cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2BGR))
    if not pontos:
        return img, 0

    desc = m.torch_model('gfpgan')
    template = np.array(_TEMPLATE_512, dtype=np.float32)
    h, w = base.shape[:2]
    mascara = _mascara()

    for i, lm in enumerate(pontos):
        reportar('rostos', i / len(pontos))
        M, _ = cv2.estimateAffinePartial2D(lm, template, method=cv2.LMEDS)
        if M is None:
            continue
        face = cv2.warpAffine(base, M, (512, 512), borderMode=cv2.BORDER_REFLECT)
        # GFPGAN trabalha com pixels em [-1, 1]
        t = torch.from_numpy(face / 127.5 - 1.0).permute(2, 0, 1)[None].to(desc.device, desc.dtype)
        with m.locks['gfpgan'], torch.inference_mode():
            res = desc.model(t)[0].float().cpu()
        res = ((res[0].clamp(-1, 1) + 1) * 127.5).permute(1, 2, 0).numpy()

        Minv = cv2.invertAffineTransform(M)
        volta = cv2.warpAffine(res, Minv, (w, h), flags=cv2.INTER_LANCZOS4)
        mask = cv2.warpAffine(mascara, Minv, (w, h))[..., None] * intensidade
        base = base * (1 - mask) + volta * mask

    out = Image.fromarray(base.clip(0, 255).round().astype(np.uint8))
    return juntar_alpha(out, alpha), len(pontos)
