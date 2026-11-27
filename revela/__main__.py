"""Inicia o Revela:  python -m revela  [--host 0.0.0.0] [--port 5000] [--abrir] [--dev]"""
import argparse
import json
import logging
import socket
import threading
import urllib.request
import webbrowser

from . import __version__, create_app
from .config import EXECUTAVEL, config


def _ja_rodando(port):
    """Se já existe um Revela nessa porta, não sobe outro: só abre o navegador."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/status', timeout=0.6) as r:
            return 'versao' in json.loads(r.read())
    except Exception:
        return False


def _porta_livre(host, port, tentativas=20):
    for p in range(port, port + tentativas):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, p))
                return p
            except OSError:
                continue
    return port  # deixa o servidor mostrar o erro


def main(argv=None):
    p = argparse.ArgumentParser(prog='revela', description='Conversor, upscale e IA para imagens — 100%% local.')
    p.add_argument('--host', default=config.host,
                   help='endereço (padrão 127.0.0.1; use 0.0.0.0 para acessar de outros aparelhos da rede)')
    p.add_argument('--port', type=int, default=config.port)
    p.add_argument('--abrir', action='store_true', help='abre o navegador ao iniciar (padrão no executável)')
    p.add_argument('--sem-abrir', action='store_true', help='não abre o navegador, nem no executável')
    p.add_argument('--dev', action='store_true', help='servidor de desenvolvimento do Flask (recarrega ao salvar)')
    p.add_argument('--version', action='version', version=f'revela {__version__}')
    a = p.parse_args(argv)
    abrir = (a.abrir or EXECUTAVEL) and not a.sem_abrir  # no executável, dois cliques já abrem o navegador

    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')

    if not a.dev:
        if _ja_rodando(a.port):
            print(f'O Revela já está aberto em http://localhost:{a.port}')
            if abrir:
                webbrowser.open(f'http://localhost:{a.port}')
            return
        porta = _porta_livre(a.host, a.port)
        if porta != a.port:
            print(f'Porta {a.port} ocupada; usando {porta}.')
            a.port = porta

    app = create_app()
    url = f'http://{"localhost" if a.host in ("127.0.0.1", "0.0.0.0") else a.host}:{a.port}'
    if abrir:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    if a.dev:
        app.run(host=a.host, port=a.port, debug=True)
        return

    try:
        from waitress import serve
    except ImportError:
        logging.warning('waitress não instalado; usando o servidor de desenvolvimento do Flask.')
        app.run(host=a.host, port=a.port, threaded=True)
        return
    print(f'\n  Revela {__version__} rodando em {url}\n  Feche esta janela para sair.\n')
    serve(app, host=a.host, port=a.port, threads=8)


if __name__ == '__main__':
    main()
