"""Utilidades de imagem compartilhadas pelos recursos de IA e pelo pipeline."""
from PIL import Image, ImageEnhance, ImageFilter


def normalizar_modo(img):
    """Deixa a imagem em RGB ou RGBA, que é o que todo o pipeline espera."""
    if img.mode in ('RGB', 'RGBA'):
        return img
    if img.mode in ('P', 'LA', 'PA') or 'transparency' in img.info:
        return img.convert('RGBA')
    return img.convert('RGB')


def separar_alpha(img):
    return img.convert('RGB'), (img.getchannel('A') if img.mode == 'RGBA' else None)


def juntar_alpha(rgb, alpha):
    if alpha is not None:
        if alpha.size != rgb.size:
            alpha = alpha.resize(rgb.size, Image.LANCZOS)
        rgb = rgb.copy()
        rgb.putalpha(alpha)
    return rgb


def nitidez(img, forca):
    if forca <= 0:
        return img
    rgb, alpha = separar_alpha(img)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=2, percent=int(60 + 90 * forca), threshold=2))
    rgb = ImageEnhance.Contrast(rgb).enhance(1 + 0.05 * forca)
    return juntar_alpha(rgb, alpha)
