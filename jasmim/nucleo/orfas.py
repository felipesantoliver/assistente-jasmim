"""Nomes que sumiram numa alteração e ainda são usados (renome ou remoção pela metade)."""

from __future__ import annotations

from jasmim.ferramentas import Contexto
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


def usos(ctx: Contexto, removidos: set[str]) -> list[str]:
    """'arquivo:linha: texto' de cada uso de um nome que não tem mais definição."""
    if not removidos:
        return []
    indice = ctx.indice
    indice.atualizar()
    achados: dict[tuple[str, int], str] = {}
    for nome in sorted(removidos):
        if _ainda_existe(indice, nome):  # só mudou de lugar
            continue
        for caminho, linha, tipo, texto in indice.buscar_referencias(nome, MAXIMO):
            if tipo != "atributo":
                achados[caminho, linha] = f"{caminho}:{linha}: {texto.strip()[:200]}"
    return list(achados.values())[:MAXIMO]
