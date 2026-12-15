"""Progresso e cancelamento de uma tarefa em andamento.

O pipeline e a IA chamam `reportar(etapa, fração)` nos pontos certos. Fora da fila
(ex.: /processar síncrono) não há ouvinte e a chamada não faz nada. Dentro da fila,
o ouvinte atualiza o status e levanta `Cancelado` se o usuário desistiu — assim a
tarefa para no próximo ponto de checagem, inclusive no meio do upscale.
"""
from contextlib import contextmanager
from contextvars import ContextVar

_ouvinte = ContextVar('revela_progresso', default=None)


class Cancelado(Exception):
    pass


def reportar(etapa, fracao=None):
    cb = _ouvinte.get()
    if cb is not None:
        cb(etapa, fracao)


@contextmanager
def ouvindo(cb):
    token = _ouvinte.set(cb)
    try:
        yield
    finally:
        _ouvinte.reset(token)


@contextmanager
def subetapa(etapa, i, n):
    """Parte `i` de `n` (ex.: um quadro de uma animação): qualquer progresso lá dentro
    vira `etapa` com a fração do todo. O cancelamento continua funcionando."""
    pai = _ouvinte.get()
    if pai is None:
        yield
        return

    def cb(_etapa, fracao):
        pai(etapa, (i + (fracao or 0)) / n)

    pai(etapa, i / n)
    token = _ouvinte.set(cb)
    try:
        yield
    finally:
        _ouvinte.reset(token)
