"""O que existe no projeto e o resumo do conteúdo de cada arquivo.

Segue a mesma visão da verificação: fora o .gitignore, os segredos e `saidas/`.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from jasmim.indice import ignorar
from jasmim.segredos import eh_segredo

MAXIMO_ARQUIVO = 20 << 20  # acima disso não há cópia; compara por tamanho e data


def dentro(caminho: Path, pasta: Path) -> bool:
    a = os.path.normcase(os.path.realpath(caminho))
    b = os.path.normcase(os.path.realpath(pasta))
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def visiveis(projeto: Path, excluir: list[Path]) -> tuple[dict[str, Path], set[str]]:
    """(arquivos, pastas). `excluir` impede copiar os próprios snapshots para dentro deles."""
    arquivos: dict[str, Path] = {}
    pastas: set[str] = set()
    for relativo, caminho, pasta in ignorar.percorrer(projeto):
        if eh_segredo(relativo) or relativo.split("/")[0] == "saidas":
            continue
        if any(dentro(caminho, p) for p in excluir):
            continue
        if pasta:
            pastas.add(relativo)
        else:
            arquivos[relativo] = caminho
    return arquivos, pastas


def resumo(caminho: Path) -> str | None:
    """None se não há um arquivo comum ali."""
    try:
        if caminho.is_symlink() or not caminho.is_file():
            return None
        info = caminho.stat()
        if info.st_size > MAXIMO_ARQUIVO:
            return f"t:{info.st_size}:{info.st_mtime_ns}"
        return hashlib.sha256(caminho.read_bytes()).hexdigest()
    except OSError:
        return "ilegivel"
