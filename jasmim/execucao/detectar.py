"""Escolhe o isolador pelo que o auto-teste mede, não pelo que deveria funcionar."""

from __future__ import annotations

import sys
from dataclasses import dataclass

from jasmim.execucao.autoteste import Relatorio, testar
from jasmim.execucao.isolador import Isolador
from jasmim.execucao.parcial import IsoladorParcial


@dataclass(frozen=True)
class Deteccao:
    isolador: Isolador
    relatorios: tuple[Relatorio, ...]  # o último é o do isolador escolhido


def _candidatos() -> tuple[list[Isolador], list[Relatorio]]:
    if sys.platform == "win32":
        from jasmim.execucao.windows import IsoladorAppContainer

        try:
            return [IsoladorAppContainer()], []
        except Exception as erro:  # sem AppContainer o app segue no modo parcial
            detalhe = f"{type(erro).__name__}: {erro}"
            return [], [Relatorio("appcontainer", erro=detalhe[:800])]
    if sys.platform.startswith("linux"):
        from jasmim.execucao import linux

        return linux.candidatos(), []
    return [], []


def detectar(*, sem_isolamento: str = "parcial", python: str = "") -> Deteccao:
    candidatos, relatorios = _candidatos()
    for isolador in candidatos:
        relatorio = testar(isolador, python)
        relatorios.append(relatorio)
        if relatorio.aprovado:
            isolador.total = relatorio.total
            isolador.permitido = relatorio.total or sem_isolamento == "parcial"
            return Deteccao(isolador, tuple(relatorios))
    parcial = IsoladorParcial()
    parcial.permitido = sem_isolamento == "parcial"
    relatorios.append(testar(parcial, python))
    return Deteccao(parcial, tuple(relatorios))
