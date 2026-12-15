"""Mensagens do servidor em português, inglês e espanhol.

O idioma vem do cabeçalho Accept-Language (a interface envia o idioma escolhido).
Para adicionar um idioma: inclua a sigla em IDIOMAS e uma tradução em cada mensagem
(e em revela/static/js/i18n.js, para a interface).
"""
IDIOMAS = ('pt', 'en', 'es')
PADRAO = 'pt'

MSG = {
    'sem_imagem': {
        'pt': 'Nenhuma imagem enviada.',
        'en': 'No image was sent.',
        'es': 'No se envió ninguna imagen.',
    },
    'valor_invalido': {
        'pt': 'Valor inválido para "{campo}".',
        'en': 'Invalid value for "{campo}".',
        'es': 'Valor no válido para "{campo}".',
    },
    'formato_invalido': {
        'pt': 'Formato inválido: {formato}',
        'en': 'Invalid format: {formato}',
        'es': 'Formato no válido: {formato}',
    },
    'proporcao_invalida': {
        'pt': 'Proporção inválida: {proporcao}',
        'en': 'Invalid aspect ratio: {proporcao}',
        'es': 'Proporción no válida: {proporcao}',
    },
    'cor_invalida': {
        'pt': 'Cor inválida.',
        'en': 'Invalid color.',
        'es': 'Color no válido.',
    },
    'corte_invalido': {
        'pt': 'Corte inválido: use "x,y,largura,altura" entre 0 e 1.',
        'en': 'Invalid crop: use "x,y,width,height" between 0 and 1.',
        'es': 'Recorte no válido: use "x,y,ancho,alto" entre 0 y 1.',
    },
    'limite_entrada': {
        'pt': 'Imagem de {w}×{h} px ({mp} MP) passa do limite de {limite} MP.',
        'en': 'A {w}×{h} px image ({mp} MP) is over the {limite} MP limit.',
        'es': 'Una imagen de {w}×{h} px ({mp} MP) supera el límite de {limite} MP.',
    },
    'limite_saida': {
        'pt': 'O resultado ficaria com {w}×{h} px — acima do limite de {limite} MP. '
              'Use uma escala menor ou reduza a imagem antes.',
        'en': 'The result would be {w}×{h} px — over the {limite} MP limit. '
              'Use a smaller scale or shrink the image first.',
        'es': 'El resultado tendría {w}×{h} px — por encima del límite de {limite} MP. '
              'Use una escala menor o reduzca la imagen antes.',
    },
    'alvo_impossivel': {
        'pt': 'Não deu para chegar em {kb} KB nesse formato. Tente JPG/WEBP/AVIF ou um alvo maior.',
        'en': "Couldn't get down to {kb} KB in this format. Try JPG/WEBP/AVIF or a bigger target.",
        'es': 'No se pudo llegar a {kb} KB en este formato. Pruebe JPG/WEBP/AVIF o un objetivo mayor.',
    },
    'nao_e_imagem': {
        'pt': 'Arquivo não reconhecido como imagem (ou formato não suportado).',
        'en': 'File not recognized as an image (or unsupported format).',
        'es': 'Archivo no reconocido como imagen (o formato no compatible).',
    },
    'bomba': {
        'pt': 'Imagem grande demais para processar com segurança.',
        'en': 'Image too large to process safely.',
        'es': 'Imagen demasiado grande para procesarla con seguridad.',
    },
    'envio_grande': {
        'pt': 'Envio grande demais. Mande menos arquivos por vez.',
        'en': 'Upload too large. Send fewer files at a time.',
        'es': 'Envío demasiado grande. Envíe menos archivos a la vez.',
    },
    'upscale_falhou': {
        'pt': 'Nenhum método de upscale funcionou.',
        'en': 'No upscale method worked.',
        'es': 'Ningún método de ampliación funcionó.',
    },
    'modelo_corrompido': {
        'pt': 'O download do modelo {arquivo} veio corrompido (SHA-256 não confere). Tente de novo.',
        'en': 'The download of model {arquivo} is corrupted (SHA-256 mismatch). Try again.',
        'es': 'La descarga del modelo {arquivo} está dañada (SHA-256 no coincide). Inténtelo de nuevo.',
    },
    'fila_cheia': {
        'pt': 'A fila está cheia ({limite} tarefas). Espere algumas terminarem.',
        'en': 'The queue is full ({limite} tasks). Wait for some to finish.',
        'es': 'La cola está llena ({limite} tareas). Espere a que terminen algunas.',
    },
    'tarefa_inexistente': {
        'pt': 'Tarefa não encontrada (já foi baixada, cancelada ou expirou).',
        'en': 'Task not found (already downloaded, canceled or expired).',
        'es': 'Tarea no encontrada (ya descargada, cancelada o caducada).',
    },
    'tarefa_nao_pronta': {
        'pt': 'A tarefa ainda não terminou.',
        'en': 'The task has not finished yet.',
        'es': 'La tarea aún no ha terminado.',
    },
    'cancelado': {
        'pt': 'Cancelado.',
        'en': 'Canceled.',
        'es': 'Cancelado.',
    },
    'animacao_grande': {
        'pt': 'Animação grande demais ({n} quadros): passa de {limite} MP somando todos.',
        'en': 'Animation too large ({n} frames): over {limite} MP across all frames.',
        'es': 'Animación demasiado grande ({n} fotogramas): supera {limite} MP en total.',
    },
    'marca_sem_logo': {
        'pt': "Escolha uma imagem para o logo da marca d'água.",
        'en': 'Choose an image for the watermark logo.',
        'es': 'Elija una imagen para el logo de la marca de agua.',
    },
    'marca_logo_grande': {
        'pt': "O logo da marca d'água passa de {mb} MB.",
        'en': 'The watermark logo is over {mb} MB.',
        'es': 'El logo de la marca de agua supera {mb} MB.',
    },
    'erro_interno': {
        'pt': 'Erro inesperado ao processar a imagem.',
        'en': 'Unexpected error while processing the image.',
        'es': 'Error inesperado al procesar la imagen.',
    },
}


def t(chave, idioma=PADRAO, **params):
    textos = MSG[chave]
    return textos.get(idioma, textos[PADRAO]).format(**params)


class Erro(ValueError):
    """Erro com mensagem traduzível. Vira HTTP 400 por padrão."""

    status = 400

    def __init__(self, chave, **params):
        self.chave, self.params = chave, params
        super().__init__(t(chave, PADRAO, **params))

    def traduzir(self, idioma):
        return t(self.chave, idioma, **self.params)


def idioma_da_requisicao(req):
    return req.accept_languages.best_match(IDIOMAS) or PADRAO
