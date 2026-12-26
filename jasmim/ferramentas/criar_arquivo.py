"""criar_arquivo: cria um arquivo novo. Só reescreve o que a própria tarefa criou."""

from __future__ import annotations

from typing import Any

from jasmim.ferramentas import importacoes
from jasmim.ferramentas.base import ESCRITA, Contexto, ErroFerramenta, Plano, Resultado, cortar
from jasmim.ferramentas.caminhos import ler_texto, recusar_binario, resolver
from jasmim.ferramentas.substituir_trecho import plano_de_edicao
from jasmim.i18n import t

NOME = "criar_arquivo"
ACAO = ESCRITA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["caminho", "conteudo"],
    "properties": {
        "caminho": {"type": "string", "minLength": 1, "maxLength": 500},
        "conteudo": {"type": "string", "maxLength": 200_000},
    },
}


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    caminho, relativo = resolver(ctx.projeto, args["caminho"], escrita=True)
    conteudo = args["conteudo"]
    recusar_binario(caminho, relativo)
    if caminho.suffix.lower() == ".py":
        conteudo = importacoes.completar("", conteudo)
    if caminho.exists():
        if relativo not in ctx.criados:
            raise ErroFerramenta("ja_existe", caminho=relativo)
        # consertar o próprio script por trechos costuma falhar: aceita a versão inteira
        lido = ler_texto(caminho, relativo)
        if lido[0] == conteudo:
            raise ErroFerramenta("ja_existe", caminho=relativo)
        return plano_de_edicao(caminho, relativo, lido, conteudo, NOME, "fer.substituido")

    def aplicar(_: str) -> Resultado:
        try:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            # "x" falha se alguém criou o arquivo depois da confirmação
            with caminho.open("x", encoding="utf-8", newline="\n") as arquivo:
                arquivo.write(conteudo)
        except FileExistsError as erro:
            raise ErroFerramenta("ja_existe", caminho=relativo) from erro
        ctx.criados.add(relativo)
        linhas = conteudo.count("\n") + (not conteudo.endswith("\n") and bool(conteudo))
        diff = "\n".join(f"+{x}" for x in conteudo.split("\n")[:80])
        return Resultado(True, t("fer.criado", caminho=relativo, linhas=linhas), diff=diff)

    return Plano(
        aplicar=aplicar,
        descricao=cortar(f"{relativo}\n\n{conteudo}", 4000),
        comando=relativo,
        confirmacao="criar_arquivo",
        alvos=(relativo,),
    )
