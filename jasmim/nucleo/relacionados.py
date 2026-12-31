"""Quais testes tocam o que mudou, e onde mais o que mudou é usado (pelo índice)."""

from __future__ import annotations

from pathlib import PurePosixPath

from jasmim.ferramentas.base import Contexto
from jasmim.nucleo.retrato import Item

MAXIMO_REFERENCIAS = 50
MAXIMO_LINHAS = 20


def eh_teste(caminho: str) -> bool:
    nome = PurePosixPath(caminho).name
    return nome.endswith(".py") and (nome.startswith("test_") or nome.endswith("_test.py"))


def _nomes(caminho: str, antes: dict[str, Item], depois: dict[str, Item]) -> set[str]:
    """Definições do arquivo (antes e depois) e o nome do módulo."""
    nomes = {PurePosixPath(caminho).stem} - {"__init__"}
    for retrato in (antes, depois):
        if caminho in retrato:
            nomes |= retrato[caminho].definidos
    return nomes


def testes(
    ctx: Contexto, mudados: list[str], antes: dict[str, Item], depois: dict[str, Item]
) -> list[str]:
    """Arquivos de teste que mudaram ou que usam algo definido no que mudou."""
    ctx.indice.atualizar()
    achados = {c for c in mudados if eh_teste(c) and c in depois}
    for caminho in mudados:
        if not caminho.endswith(".py") or eh_teste(caminho):
            continue
        modulo = PurePosixPath(caminho).stem
        achados |= {
            c for c in depois if PurePosixPath(c).name in (f"test_{modulo}.py", f"{modulo}_test.py")
        }
        for nome in _nomes(caminho, antes, depois):
            referencias = ctx.indice.buscar_referencias(nome, MAXIMO_REFERENCIAS)
            achados |= {r[0] for r in referencias if eh_teste(r[0]) and r[0] in depois}
    return sorted(achados)


def usos(
    ctx: Contexto, mudados: list[str], antes: dict[str, Item], depois: dict[str, Item]
) -> list[str]:
    """'arquivo:linha: texto' de quem usa o que está nos arquivos mudados (busca ampliada)."""
    ctx.indice.atualizar()
    linhas: dict[tuple[str, int], str] = {}
    for caminho in mudados:
        if not caminho.endswith(".py"):
            continue
        for nome in sorted(_nomes(caminho, antes, depois)):
            for arquivo, linha, _, texto in ctx.indice.buscar_referencias(nome, 10):
                if arquivo != caminho:
                    linhas[arquivo, linha] = f"{arquivo}:{linha}: {texto.strip()[:160]}"
    return list(linhas.values())[:MAXIMO_LINHAS]
