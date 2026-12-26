"""Antes de chamar o modelo: o gabarito de cada tarefa tem que passar pelo executor isolado.

Sem isto, um computador em que o pytest não roda reprovaria o modelo horas a fio.
"""

from __future__ import annotations

import importlib.util
import shutil
from collections.abc import Callable
from pathlib import Path

from jasmim.medicao import correcao
from jasmim.medicao.checagens import DEPENDENCIAS
from jasmim.medicao.tarefas import Caso, gravar


def faltando(casos: list[Caso]) -> list[str]:
    """Módulos Python necessários para as tarefas escolhidas e não instalados."""
    modulos = {"pytest", "ruff"} | {
        DEPENDENCIAS[c.checagem] for c in casos if c.checagem in DEPENDENCIAS
    }
    return sorted(m for m in modulos if importlib.util.find_spec(m) is None)


def aplicar_gabarito(caso: Caso, projeto: Path, rodar: correcao.Rodar) -> str:
    gravar(projeto, caso.gabarito)
    if caso.executa:
        r = rodar(["python", caso.executa], projeto)
        if r.codigo != 0:
            return f"o script do gabarito falhou: {(r.erros or r.saida)[-300:]}"
    return ""


def conferir(
    casos: list[Caso],
    pasta: Path,
    rodar: correcao.Rodar,
    avisar: Callable[[str, str], None] = lambda *_: None,
) -> dict[str, str]:
    """{tarefa: motivo} das que o gabarito não passa. Vazio é o esperado."""
    falhas = {}
    for caso in casos:
        if caso.tipo == "pergunta":
            continue
        projeto = (pasta / caso.id / "projeto").resolve()
        shutil.rmtree(pasta / caso.id, ignore_errors=True)
        projeto.mkdir(parents=True)
        gravar(projeto, caso.arquivos)
        motivo = aplicar_gabarito(caso, projeto, rodar)
        if not motivo:
            motivo = correcao.corrigir(caso, projeto, pasta / caso.id / "correcao", rodar).motivo
        avisar(caso.id, motivo)
        if motivo:
            falhas[caso.id] = motivo
        else:
            shutil.rmtree(pasta / caso.id, ignore_errors=True)
    return falhas
