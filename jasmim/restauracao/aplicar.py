"""Leva os arquivos de volta ao estado de um ponto.

Grava primeiro o que mudou ou sumiu (inclusive o .gitignore) e só depois apaga o que é novo,
com as diferenças recalculadas: um arquivo que só ficou visível porque a tarefa mexeu no
.gitignore não é apagado. Cada gravação é atômica e repetir a operação é seguro.
"""

from __future__ import annotations

import contextlib
import os
import shutil
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any

from jasmim.restauracao.armazem import Armazem
from jasmim.restauracao.base import Resultado
from jasmim.restauracao.foto import dentro

SUFIXO = ".jasmim-tmp"


def _destino(projeto: Path, relativo: str) -> Path:
    destino = projeto / relativo
    if not dentro(destino.parent, projeto):  # link criado no meio do caminho
        raise OSError("fora do projeto")
    return destino


def _gravar(destino: Path, bruto: bytes, modo: int) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_name(destino.name + SUFIXO)
    try:
        temporario.write_bytes(bruto)
        os.chmod(temporario, modo)
        os.replace(temporario, destino)  # um link no destino é trocado, não seguido
    finally:
        temporario.unlink(missing_ok=True)


def _limpar_pastas(projeto: Path, apagados: list[str], antigas: set[str]) -> None:
    """Remove as pastas que a tarefa criou e que ficaram vazias."""
    candidatas = {str(p) for a in apagados for p in PurePosixPath(a).parents} - {"."}
    for relativo in sorted(candidatas - antigas, key=len, reverse=True):
        pasta = projeto / relativo
        if not pasta.is_dir() or not dentro(pasta, projeto):
            continue
        shutil.rmtree(pasta / "__pycache__", ignore_errors=True)
        with contextlib.suppress(OSError):  # ainda tem algo que não é da tarefa
            pasta.rmdir()


def restaurar(
    projeto: Path,
    manifesto: dict[str, Any],
    armazem: Armazem,
    diferencas: Callable[[], dict[str, str | None]],
    donos: set[str] | None,
) -> Resultado:
    """`donos` limita o que pode ser tocado; None vale para tudo que difere do ponto."""
    arquivos, sem_copia = manifesto["arquivos"], manifesto["sem_copia"]

    def alvo() -> list[str]:
        return sorted(c for c in diferencas() if donos is None or c in donos)

    gravar = [c for c in alvo() if c in arquivos and c not in sem_copia]
    for caminho in gravar:
        armazem.ler(arquivos[caminho]["digest"])  # confere todos antes de mudar qualquer um
    restaurados: list[str] = []
    removidos: list[str] = []
    erros: list[str] = []
    for caminho in gravar:
        item = arquivos[caminho]
        try:
            _gravar(_destino(projeto, caminho), armazem.ler(item["digest"]), item["modo"])
            restaurados.append(caminho)
        except OSError as erro:
            erros.append(f"{caminho}: {erro}")

    def apagar(caminhos: list[str]) -> None:
        for caminho in caminhos:
            try:
                _destino(projeto, caminho).unlink()
                removidos.append(caminho)
            except FileNotFoundError:
                pass
            except OSError as erro:
                erros.append(f"{caminho}: {erro}")

    # um .gitignore novo pode tornar visível o que já existia: ele sai antes do resto
    apagar([c for c in alvo() if c not in arquivos and PurePosixPath(c).name == ".gitignore"])
    apagar([c for c in alvo() if c not in arquivos])
    _limpar_pastas(projeto, removidos, set(manifesto["pastas"]))
    sobrou = [c for c in alvo() if c not in sem_copia]
    erros += [f"{c}: não voltou ao estado anterior" for c in sobrou if not erros]
    faltam = tuple(c for c in alvo() if c in sem_copia)
    ok = not erros and not faltam
    return Resultado(
        ok,
        "" if ok else "falha",
        restaurados=tuple(restaurados),
        removidos=tuple(removidos),
        sem_copia=faltam,
        erros=tuple(erros),
    )
