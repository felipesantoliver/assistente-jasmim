"""Nomes que sumiram numa alteração e ainda são usados (renome ou remoção pela metade)."""

from __future__ import annotations

import ast
import warnings

from jasmim.ferramentas import Contexto
from jasmim.i18n import t
from jasmim.indice import simbolos
from jasmim.indice.indice import Indice

MAXIMO = 10


def definidos(ctx: Contexto, caminho: str) -> set[str]:
    """Funções, classes e constantes do topo de um arquivo Python."""
    if not caminho.endswith(".py"):
        return set()
    try:
        codigo = (ctx.projeto / caminho).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return set()
    extraido = simbolos.extrair(codigo)
    if extraido is None:
        return set()
    return {s.nome for s in extraido[0] if s.qualificado == s.nome}


def _ainda_existe(indice: Indice, nome: str) -> bool:
    # a busca cai para nome parcial quando não há exato, por isso a conferência
    return any(
        assinatura.split("(")[0].split()[-1] == nome
        for *_, assinatura in indice.buscar_simbolos(nome, 5)
    )


def _apelidos(linhas: list[str], nome: str) -> dict[int, str]:
    """Linha -> nome original, para cada `import original as nome` do arquivo."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            arvore = ast.parse("\n".join(linhas))
    except (SyntaxError, ValueError, RecursionError):
        return {}
    return {
        item.lineno: item.name.rsplit(".", 1)[-1]
        for no in ast.walk(arvore)
        if isinstance(no, ast.Import | ast.ImportFrom)
        for item in no.names
        if item.asname == nome
    }


def _do_nome(ctx: Contexto, nome: str, novos: set[str]) -> dict[tuple[str, int], str]:
    indice = ctx.indice
    refs = [r for r in indice.buscar_referencias(nome, MAXIMO) if r[2] != "atributo"]
    apelidados = {c for c, *_ in indice.buscar_texto(f"as {nome}", MAXIMO) if c.endswith(".py")}
    achados: dict[tuple[str, int], str] = {}
    for caminho in sorted({r[0] for r in refs} | apelidados):
        try:
            linhas = (ctx.projeto / caminho).read_text(encoding="utf-8-sig").split("\n")
        except (OSError, UnicodeError):
            linhas = []
        apelidos = _apelidos(linhas, nome)
        usados = {n: texto for c, n, _, texto in refs if c == caminho}
        if not apelidos:
            for n, texto in usados.items():
                achados[caminho, n] = f"{caminho}:{n}: {texto.strip()[:200]}"
            continue
        # o nome é definido pelo import: só é sobra se apelida o que a tarefa acabou de criar
        renomeados = [original for original in apelidos.values() if original in novos]
        if not renomeados:
            continue
        novo = renomeados[0]
        for n, original in apelidos.items():
            if original in novos:
                nota = t("ctx.apelido", novo=original, nome=nome)
                achados[caminho, n] = f"{caminho}:{n}: {linhas[n - 1].strip()[:200]}  <- {nota}"
        for n, texto in usados.items():
            if n not in apelidos:
                nota = t("ctx.trocar", novo=novo, nome=nome)
                achados[caminho, n] = f"{caminho}:{n}: {texto.strip()[:200]}  <- {nota}"
    return achados


def usos(ctx: Contexto, removidos: set[str], novos: set[str] = frozenset()) -> list[str]:
    """'arquivo:linha: texto' de cada ponto que ainda carrega um nome sem definição."""
    if not removidos:
        return []
    ctx.indice.atualizar()
    achados: dict[tuple[str, int], str] = {}
    for nome in sorted(removidos):
        if not _ainda_existe(ctx.indice, nome):  # se existe, só mudou de lugar
            achados |= _do_nome(ctx, nome, novos)
    return list(achados.values())[:MAXIMO]
