"""Fila de processamento em memória, com progresso e cancelamento.

Cada imagem enviada vira uma tarefa. `config.workers` threads processam as tarefas
na ordem de chegada; o resto espera. A interface consulta o status, baixa o resultado
e pode cancelar a qualquer momento — inclusive no meio do upscale.

Nada vai para o disco: os bytes da entrada e do resultado ficam em memória e somem
quando o resultado é baixado, a tarefa é cancelada ou o prazo (`resultado_min`) expira.
"""
import io
import logging
import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from . import pipeline
from .config import config
from .i18n import Erro
from .progresso import Cancelado, ouvindo

log = logging.getLogger(__name__)

AGUARDANDO, PROCESSANDO, PRONTO, ERRO, CANCELADO = 'fila', 'processando', 'pronto', 'erro', 'cancelado'


@dataclass
class Tarefa:
    id: str
    entrada: bytes
    nome: str
    opcoes: pipeline.Opcoes
    status: str = AGUARDANDO
    etapa: str = ''
    progresso: float = 0.0
    erro: Erro | None = None
    resultado: bytes | None = None
    formato: str = ''
    info: dict = field(default_factory=dict)
    cancelar: threading.Event = field(default_factory=threading.Event)
    criada: float = field(default_factory=time.monotonic)
    terminou: float = 0.0

    @property
    def filename(self):
        return f'{self.nome}.{pipeline.EXTENSOES[self.formato]}' if self.formato else self.nome


class Fila:
    def __init__(self, workers=None):
        self._tarefas = OrderedDict()
        self._cond = threading.Condition()
        self._workers = workers or config.workers
        self._threads = []

    # ------------------------------------------------------------ interface pública

    def adicionar(self, entrada, nome, opcoes):
        self._iniciar()
        with self._cond:
            self._limpar_expiradas()
            ativas = sum(t.status in (AGUARDANDO, PROCESSANDO) for t in self._tarefas.values())
            if ativas >= config.fila_max:
                e = Erro('fila_cheia', limite=config.fila_max)
                e.status = 503
                raise e
            t = Tarefa(secrets.token_urlsafe(16), entrada, nome, opcoes)
            self._tarefas[t.id] = t
            self._cond.notify()
            return t

    def obter(self, tid):
        with self._cond:
            t = self._tarefas.get(tid)
        if t is None:
            e = Erro('tarefa_inexistente')
            e.status = 404
            raise e
        return t

    def posicao(self, t):
        """1 = próxima a ser processada; 0 = não está esperando."""
        if t.status != AGUARDANDO:
            return 0
        with self._cond:
            esperando = [x for x in self._tarefas.values() if x.status == AGUARDANDO]
        return esperando.index(t) + 1 if t in esperando else 0

    def retirar(self, tid):
        """Entrega o resultado e esquece a tarefa (libera a memória)."""
        t = self.obter(tid)
        if t.status != PRONTO:
            e = Erro('tarefa_nao_pronta')
            e.status = 409
            raise e
        with self._cond:
            self._tarefas.pop(tid, None)
        return t

    def cancelar(self, tid):
        t = self.obter(tid)
        t.cancelar.set()
        with self._cond:
            if t.status == AGUARDANDO:
                t.status = CANCELADO
            if t.status != PROCESSANDO:  # a que está rodando sai sozinha no próximo ponto de checagem
                self._tarefas.pop(tid, None)
        return t

    def resumo(self):
        with self._cond:
            ts = list(self._tarefas.values())
        return {
            'workers': self._workers,
            'aguardando': sum(t.status == AGUARDANDO for t in ts),
            'processando': sum(t.status == PROCESSANDO for t in ts),
            'prontas': sum(t.status == PRONTO for t in ts),
        }

    # ------------------------------------------------------------ interno

    def _iniciar(self):
        with self._cond:
            if self._threads:
                return
            for i in range(self._workers):
                th = threading.Thread(target=self._trabalhar, name=f'revela-fila-{i}', daemon=True)
                th.start()
                self._threads.append(th)

    def _proxima(self):
        with self._cond:
            while True:
                for t in self._tarefas.values():
                    if t.status == AGUARDANDO:
                        t.status = PROCESSANDO
                        return t
                self._cond.wait(timeout=60)
                self._limpar_expiradas()

    def _trabalhar(self):
        while True:
            t = self._proxima()
            self._executar(t)

    def _executar(self, t):
        def ouvinte(etapa, fracao):
            if t.cancelar.is_set():
                raise Cancelado
            t.etapa = etapa
            if fracao is not None:
                t.progresso = fracao

        try:
            with ouvindo(ouvinte):
                dados, fmt, info = pipeline.executar(io.BytesIO(t.entrada), t.opcoes)
                ouvinte('salvando', 1.0)
            t.resultado, t.formato, t.info = dados, fmt, info
            t.status = PRONTO
        except Cancelado:
            t.status = CANCELADO
        except Erro as e:
            t.erro, t.status = e, ERRO
        except Exception as e:  # imagem inválida, falta de memória, bug…
            t.erro, t.status = _como_erro(e), ERRO
            if t.erro.chave == 'erro_interno':
                log.exception('Tarefa %s falhou', t.id)
        finally:
            t.entrada = b''  # não precisamos mais da entrada
            t.terminou = time.monotonic()
            with self._cond:
                if t.status == CANCELADO:
                    self._tarefas.pop(t.id, None)

    def _limpar_expiradas(self):
        prazo = time.monotonic() - config.resultado_min * 60
        for tid in [tid for tid, t in self._tarefas.items() if t.terminou and t.terminou < prazo]:
            del self._tarefas[tid]


def _como_erro(e):
    from PIL import Image, UnidentifiedImageError

    if isinstance(e, UnidentifiedImageError):
        return Erro('nao_e_imagem')
    if isinstance(e, Image.DecompressionBombError):
        return Erro('bomba')
    err = Erro('erro_interno')
    err.status = 500
    return err


fila = Fila()
