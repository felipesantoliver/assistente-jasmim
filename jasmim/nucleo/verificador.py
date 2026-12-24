"""Verificação depois das alterações. A real (ruff, testes, 3 tentativas) vem no lote 4."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from jasmim.ferramentas.base import Contexto


@dataclass(frozen=True)
class Verificacao:
    ok: bool
    resumo: str = ""  # volta ao modelo quando falha


class Verificador(Protocol):
    def verificar(self, ctx: Contexto, arquivos: list[str]) -> Verificacao: ...


class VerificadorNulo:
    def verificar(self, ctx: Contexto, arquivos: list[str]) -> Verificacao:
        return Verificacao(True)
