"""Estado dos arquivos do projeto num instante, para saber o que a tarefa mudou.

Compara o conteúdo, não as ações: o que um comando de `executar` grava ou apaga também aparece.
`saidas/` fica de fora (são entregas), como as pastas que o índice ignora.
"""

from __future__ import annotations

import ast
import hashlib
import json
import tomllib
import warnings
from dataclasses import dataclass
from pathlib import Path

from jasmim.indice import ignorar, simbolos
from jasmim.segredos import eh_segredo

MAXIMO_LIDO = 20 << 20  # acima disso, compara só tamanho e data
COM_SINTAXE = (".py", ".pyw", ".json", ".toml")


@dataclass(frozen=True)
class Item:
    digest: str
    definidos: frozenset[str] = frozenset()  # funções, classes e constantes do topo
    valido: bool = True  # False: já não passava na conferência de sintaxe


def erro_de_sintaxe(caminho: str, bruto: bytes) -> str:
    """'' se o arquivo é legível (ou de um tipo que não conferimos)."""
    sufixo = Path(caminho).suffix.lower()
    if sufixo not in COM_SINTAXE:
        return ""
    try:
        if sufixo in (".py", ".pyw"):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ast.parse(bruto, filename=caminho)
        elif sufixo == ".json":
            json.loads(bruto.decode("utf-8-sig"))
        else:
            tomllib.loads(bruto.decode("utf-8-sig"))
    except SyntaxError as erro:
        return f"{caminho}:{erro.lineno or 0}: {erro.msg}"
    except (ValueError, RecursionError) as erro:
        linha = getattr(erro, "lineno", 0)
        return f"{caminho}:{linha}: {str(erro)[:200]}"
    return ""


def _definidos(caminho: str, bruto: bytes) -> frozenset[str]:
    if not caminho.endswith((".py", ".pyw")):
        return frozenset()
    extraido = simbolos.extrair(bruto.decode("utf-8-sig", errors="replace"))
    if extraido is None:
        return frozenset()
    return frozenset(s.nome for s in extraido[0] if s.qualificado == s.nome)


def _item(relativo: str, caminho: Path) -> Item | None:
    try:
        info = caminho.stat()
        if info.st_size > MAXIMO_LIDO:
            return Item(f"{info.st_size}:{info.st_mtime_ns}")
        bruto = caminho.read_bytes()
    except OSError:
        return None
    return Item(
        hashlib.sha256(bruto).hexdigest(),
        _definidos(relativo, bruto),
        not erro_de_sintaxe(relativo, bruto),
    )


def tirar(projeto: Path, tocados: list[str] = ()) -> dict[str, Item]:
    """Caminho relativo (com '/') -> resumo do conteúdo.

    `tocados` entra mesmo que o .gitignore exclua: o que a tarefa gravou é sempre conferido.
    """
    itens: dict[str, Item] = {}
    arquivos = [(r, c) for r, c, pasta in ignorar.percorrer(projeto) if not pasta]
    arquivos += [(r, Path(projeto) / r) for r in tocados]
    for relativo, caminho in arquivos:
        if relativo in itens or eh_segredo(relativo) or relativo.split("/")[0] == "saidas":
            continue
        item = _item(relativo, caminho) if caminho.is_file() else None
        if item:
            itens[relativo] = item
    return itens


def alterados(antes: dict[str, Item], depois: dict[str, Item]) -> list[str]:
    """Arquivos novos, modificados ou apagados, em ordem."""
    return sorted(
        c
        for c in antes.keys() | depois.keys()
        if c not in antes or c not in depois or antes[c].digest != depois[c].digest
    )


def nomes_removidos(antes: dict[str, Item], depois: dict[str, Item]) -> set[str]:
    """Definições que existiam num arquivo mudado ou apagado e não estão mais nele."""
    removidos: set[str] = set()
    for caminho in alterados(antes, depois):
        velho = antes.get(caminho)
        if velho:
            novo = depois.get(caminho)
            removidos |= velho.definidos - (novo.definidos if novo else frozenset())
    return removidos


def nomes_novos(antes: dict[str, Item], depois: dict[str, Item]) -> set[str]:
    """Definições que apareceram num arquivo mudado ou criado."""
    novos: set[str] = set()
    for caminho in alterados(antes, depois):
        novo = depois.get(caminho)
        if novo:
            velho = antes.get(caminho)
            novos |= novo.definidos - (velho.definidos if velho else frozenset())
    return novos
