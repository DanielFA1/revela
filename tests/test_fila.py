import io
import threading
import time
from dataclasses import replace

import pytest
from conftest import gerar
from PIL import Image

from revela import fila as modfila
from revela import pipeline
from revela.progresso import Cancelado, ouvindo, reportar


def criar(client, arquivo=None, **opcoes):
    data = {'imagem': (arquivo or gerar(), 'foto.png'), **{k: str(v) for k, v in opcoes.items()}}
    return client.post('/tarefas', data=data, content_type='multipart/form-data')


def esperar(client, tid, ate=('pronto', 'erro'), limite=20, **kw):
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        j = client.get(f'/tarefas/{tid}', **kw).get_json()
        if j['status'] in ate:
            return j
        time.sleep(0.02)
    raise AssertionError(f'tarefa não terminou: {j}')


@pytest.fixture(autouse=True)
def fila_nova(monkeypatch):
    """Cada teste usa uma fila própria, com 1 worker, para não depender da ordem."""
    from revela import web

    f = modfila.Fila(workers=1)
    monkeypatch.setattr(modfila, 'fila', f)
    monkeypatch.setattr(web, 'fila', f)
    return f


def test_tarefa_completa(client):
    r = criar(client, formato='WEBP', escala=2, metodo='classico', nome='saida')
    assert r.status_code == 202
    tid = r.get_json()['id']
    j = esperar(client, tid)
    assert j['status'] == 'pronto', j
    assert j['arquivo'] == 'saida.webp'
    assert j['info']['depois'] == '240x160'

    r = client.get(f'/tarefas/{tid}/resultado')
    assert r.mimetype == 'image/webp'
    assert r.headers['X-Metodo'] == 'classico'
    # entregue = esquecida: a memória é liberada
    assert client.get(f'/tarefas/{tid}').status_code == 404


def test_tarefa_com_corte(client):
    tid = criar(client, gerar(size=(200, 100)), corte='0,0,0.5,1').get_json()['id']
    assert esperar(client, tid)['info']['depois'] == '100x100'


def test_erro_vira_status(client):
    tid = criar(client, io.BytesIO(b'lixo')).get_json()['id']
    j = esperar(client, tid)
    assert j['status'] == 'erro' and j['codigo'] == 'nao_e_imagem'
    assert client.get(f'/tarefas/{tid}/resultado').status_code == 409


def test_erro_traduzido(client):
    tid = criar(client, alvo_kb=1, formato='BMP').get_json()['id']
    j = esperar(client, tid, headers={'Accept-Language': 'en'})
    assert j['erro'].startswith("Couldn't get down to")


def test_pdf_nao_entra_na_fila(client):
    assert criar(client, formato='PDF').status_code == 400


def test_inexistente(client):
    assert client.get('/tarefas/nada').status_code == 404
    assert client.delete('/tarefas/nada').status_code == 404


def test_posicao_e_cancelamento(client, monkeypatch):
    """Uma tarefa lenta ocupa o único worker; as outras esperam e podem ser canceladas."""
    liberar = threading.Event()
    original = pipeline.processar

    def lento(img, o, info):
        while not liberar.is_set():
            reportar('upscale', 0.5)  # ponto de checagem: é aqui que o cancelamento acontece
            time.sleep(0.01)
        return original(img, o, info)

    monkeypatch.setattr(pipeline, 'processar', lento)
    a, b, c = (criar(client).get_json()['id'] for _ in range(3))
    esperar(client, a, ate=('processando',))
    assert client.get(f'/tarefas/{b}').get_json()['posicao'] == 1
    assert client.get(f'/tarefas/{c}').get_json()['posicao'] == 2

    # cancelar uma que espera: some na hora e a próxima sobe de posição
    assert client.delete(f'/tarefas/{b}').get_json()['status'] == 'cancelado'
    assert client.get(f'/tarefas/{b}').status_code == 404
    assert client.get(f'/tarefas/{c}').get_json()['posicao'] == 1

    # cancelar a que está rodando: para no próximo ponto de checagem
    client.delete(f'/tarefas/{a}')
    fim = time.monotonic() + 5
    while client.get(f'/tarefas/{a}').status_code != 404:
        assert time.monotonic() < fim
        time.sleep(0.02)

    liberar.set()
    assert esperar(client, c)['status'] == 'pronto'


def test_fila_cheia(client, monkeypatch):
    monkeypatch.setattr(modfila, 'config', replace(modfila.config, fila_max=1))
    bloqueio = threading.Event()
    monkeypatch.setattr(pipeline, 'executar', lambda *a: bloqueio.wait(5))
    assert criar(client).status_code == 202
    r = criar(client)
    assert r.status_code == 503 and r.get_json()['codigo'] == 'fila_cheia'
    bloqueio.set()


def test_resultado_expira(fila_nova, monkeypatch):
    t = fila_nova.adicionar(gerar().getvalue(), 'x', pipeline.Opcoes())
    fim = time.monotonic() + 10
    while t.status != 'pronto':
        assert time.monotonic() < fim
        time.sleep(0.02)
    monkeypatch.setattr(modfila, 'config', replace(modfila.config, resultado_min=1))
    t.terminou -= 61
    with fila_nova._cond:
        fila_nova._limpar_expiradas()
    with pytest.raises(ValueError):
        fila_nova.obter(t.id)


def test_upscale_reporta_progresso_e_cancela(monkeypatch):
    """O Real-ESRGAN reporta cada bloco — é o que permite cancelar no meio."""
    torch = pytest.importorskip('torch')

    from revela.ia import modelos, upscale

    class Falso:
        scale = 4
        device = torch.device('cpu')
        dtype = torch.float32

        @staticmethod
        def model(t):
            return torch.nn.functional.interpolate(t, scale_factor=4)

    monkeypatch.setattr(modelos, 'torch_model', lambda chave: Falso)
    vistos = []
    with ouvindo(lambda etapa, f: vistos.append(f)):
        out = upscale.realesrgan(Image.new('RGB', (100, 60)), 4, tile=32)
    assert out.size == (400, 240)
    assert len(vistos) == 4 * 2 and vistos[0] == 0

    def cancelar(etapa, f):
        if f and f > 0.3:
            raise Cancelado
    with ouvindo(cancelar), pytest.raises(Cancelado):
        upscale.realesrgan(Image.new('RGB', (100, 60)), 4, tile=32)
