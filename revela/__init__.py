"""Revela — conversor, upscale e IA para imagens, 100% local."""
__version__ = '1.1.0'


def create_app(**overrides):
    """App factory do Flask. `overrides` vai para app.config (útil nos testes)."""
    from flask import Flask
    from PIL import Image

    from .config import config

    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = config.max_upload_mb * 1024 * 1024
    app.config.update(overrides)

    # o limite real é checado em pipeline.verificar_tamanho; este é a rede de segurança do Pillow
    Image.MAX_IMAGE_PIXELS = config.max_entrada_mp * 1_000_000 * 2

    from .web import bp
    app.register_blueprint(bp)

    from flask import request

    @app.after_request
    def cabecalhos(resp):
        # imagens enviadas/processadas não ficam no cache do navegador (disco)
        if request.path.startswith(('/tarefas', '/processar', '/converter', '/miniatura')):
            resp.headers['Cache-Control'] = 'no-store'
        resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
        resp.headers.setdefault('Referrer-Policy', 'no-referrer')
        resp.headers.setdefault('X-Frame-Options', 'DENY')
        return resp

    return app
