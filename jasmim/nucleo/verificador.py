"""Contrato da verificação feita depois das alterações. A real está em `verificacao.py`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from jasmim.ferramentas.base import Contexto
from jasmim.restauracao import Restauracao


@dataclass(frozen=True)
class Verificacao:
    ok: bool
    resumo: str = ""  # volta ao modelo quando falha
    passo: str = ""  # sintaxe, ruff, testes_relacionados, testes, fumaca, impacto
    notas: tuple[str, ...] = ()  # o que não foi verificado, e por quê


class Verificador(Protocol):
    def verificar(self, ctx: Contexto, mudancas: Restauracao) -> Verificacao: ...


class VerificadorNulo:
    def verificar(self, ctx: Contexto, mudancas: Restauracao) -> Verificacao:
        return Verificacao(True)
