"""ver: lê arquivo (inteiro, outline, função ou trecho) ou lista pasta. No máximo 80 linhas."""

from __future__ import annotations

from itertools import islice
from pathlib import Path
from typing import Any

from jasmim.ferramentas.base import (
    LEITURA,
    MAX_LINHAS,
    Contexto,
    ErroFerramenta,
    Plano,
    Resultado,
    cortar,
    numerar,
)
from jasmim.ferramentas.caminhos import ler_texto, resolver
from jasmim.i18n import t
from jasmim.indice import ignorar, simbolos
from jasmim.segredos import eh_segredo, mascarar

NOME = "ver"
ACAO = LEITURA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "caminho": {"type": "string", "maxLength": 500},
        "modo": {"enum": ["auto", "outline", "funcao", "trecho", "pasta"]},
        "simbolo": {"type": "string", "minLength": 1, "maxLength": 200},
        "linha_inicial": {"type": "integer", "minimum": 1},
        "linha_final": {"type": "integer", "minimum": 1},
    },
}


def _pasta(ctx: Contexto, relativo: str) -> str:
    def entradas():
        for rel, caminho, eh_pasta in ignorar.percorrer(ctx.projeto, relativo):
            if eh_segredo(rel):
                continue
            nivel = rel[len(relativo) :].lstrip("/").count("/")
            if nivel > 1:
                continue
            if eh_pasta:
                yield f"{rel}/"
            else:
                yield f"{rel} ({caminho.stat().st_size} B)"

    linhas = list(islice(entradas(), MAX_LINHAS + 1))
    if not linhas:
        return t("fer.pasta_vazia")
    if len(linhas) > MAX_LINHAS:
        linhas[MAX_LINHAS:] = [t("fer.mais_itens")]
    return "\n".join(linhas)


def _trecho(linhas: list[str], inicio: int, fim: int) -> str:
    total = len(linhas)
    if inicio > total:
        raise ErroFerramenta("linha_fora", total=total)
    fim = min(fim, total, inicio + MAX_LINHAS - 1)
    texto = numerar(linhas[inicio - 1 : fim], inicio)
    if fim < total:
        texto += "\n" + t("fer.ha_mais_linhas", fim=fim, total=total)
    return texto


def _outline(texto: str, relativo: str, linhas: list[str]) -> str:
    extraido = simbolos.extrair(texto) if relativo.endswith((".py", ".pyw")) else None
    if extraido and extraido[0]:
        itens = [f"{s.linha}-{s.linha_fim}: {s.assinatura}" for s in extraido[0]]
        if len(itens) > MAX_LINHAS:
            itens[MAX_LINHAS:] = [t("fer.mais_itens")]
        return "\n".join(itens)
    if relativo.endswith(".md"):
        titulos = [f"{n}: {x}" for n, x in enumerate(linhas, 1) if x.startswith("#")]
        if titulos:
            return "\n".join(titulos[:MAX_LINHAS])
    return _trecho(linhas, 1, MAX_LINHAS)


def _funcao(texto: str, relativo: str, linhas: list[str], nome: str) -> str:
    extraido = simbolos.extrair(texto)
    if extraido is None:
        raise ErroFerramenta("sintaxe", caminho=relativo)
    achados = [s for s in extraido[0] if nome in (s.nome, s.qualificado)]
    if not achados:
        raise ErroFerramenta("simbolo_nao_achado", simbolo=nome, caminho=relativo)
    if len(achados) > 1 and not any(s.qualificado == nome for s in achados):
        opcoes = ", ".join(s.qualificado for s in achados)
        raise ErroFerramenta("simbolo_ambiguo", simbolo=nome, opcoes=opcoes)
    alvo = next((s for s in achados if s.qualificado == nome), achados[0])
    return _trecho(linhas, alvo.linha, alvo.linha_fim)


def _ler(ctx: Contexto, caminho: Path, relativo: str, args: dict[str, Any]) -> str:
    modo = args.get("modo", "auto")
    if modo == "pasta" or (modo == "auto" and caminho.is_dir()):
        if not caminho.is_dir():
            raise ErroFerramenta("nao_e_pasta", caminho=relativo)
        return _pasta(ctx, relativo)
    texto, _, _ = ler_texto(caminho, relativo)
    linhas = texto.removesuffix("\n").split("\n") if texto else []
    if not linhas:
        return t("fer.arquivo_vazio")
    if modo == "outline":
        return _outline(texto, relativo, linhas)
    if modo == "funcao":
        if "simbolo" not in args:
            raise ErroFerramenta("falta_argumento", nome="simbolo")
        return _funcao(texto, relativo, linhas, args["simbolo"])
    inicio = args.get("linha_inicial")
    if modo == "trecho" or inicio or "linha_final" in args:
        inicio = inicio or 1
        fim = args.get("linha_final", inicio + MAX_LINHAS - 1)
        if fim < inicio:
            raise ErroFerramenta("intervalo_invalido")
        return _trecho(linhas, inicio, fim)
    if len(linhas) <= MAX_LINHAS:
        return numerar(linhas, 1)
    cabecalho = t("fer.arquivo_longo", total=len(linhas))
    return cabecalho + "\n" + _outline(texto, relativo, linhas)


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    caminho, relativo = resolver(ctx.projeto, args.get("caminho") or ".")
    if not caminho.exists():
        raise ErroFerramenta("nao_existe", caminho=relativo)
    return Plano(
        aplicar=lambda _: Resultado(True, cortar(mascarar(_ler(ctx, caminho, relativo, args)))),
        comando=relativo or ".",
    )
