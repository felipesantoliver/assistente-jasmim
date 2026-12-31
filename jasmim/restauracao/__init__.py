"""Pontos de restauração por tarefa (Desfazer).

Só há o backend de cópias (plano aprovado em 2026-12-29). Um backend de git sombra, se vier,
implementa a mesma interface de `base.Restaurador` e é escolhido em `criar`.
"""

from __future__ import annotations

from jasmim.config import Config
from jasmim.ferramentas.base import Contexto
from jasmim.restauracao.base import ErroRestauracao, Ponto, Restaurador, Resultado, SemRestaurador
from jasmim.restauracao.copias import CopiasRestaurador

__all__ = [
    "CopiasRestaurador",
    "ErroRestauracao",
    "Ponto",
    "Restaurador",
    "Resultado",
    "SemRestaurador",
    "criar",
]


def criar(cfg: Config, ctx: Contexto, pedido: str = "") -> CopiasRestaurador:
    return CopiasRestaurador(cfg.dados.raiz, ctx.projeto, pedido)
