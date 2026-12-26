"""acrescentar_ao_arquivo: põe conteúdo no fim de um arquivo que já existe."""

from __future__ import annotations

from typing import Any

from jasmim.ferramentas import importacoes
from jasmim.ferramentas.base import ESCRITA, Contexto, ErroFerramenta, Plano
from jasmim.ferramentas.caminhos import ler_texto, recusar_binario, resolver
from jasmim.ferramentas.substituir_trecho import plano_de_edicao

NOME = "acrescentar_ao_arquivo"
ACAO = ESCRITA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["caminho", "conteudo"],
    "properties": {
        "caminho": {"type": "string", "minLength": 1, "maxLength": 500},
        "conteudo": {"type": "string", "minLength": 1, "maxLength": 200_000},
    },
}


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    caminho, relativo = resolver(ctx.projeto, args["caminho"], escrita=True)
    recusar_binario(caminho, relativo)
    texto, fim, bom = ler_texto(caminho, relativo)
    novo = args["conteudo"].replace("\r\n", "\n").strip("\n")
    if not novo.strip():
        raise ErroFerramenta("sem_mudanca")
    # repetir um bloco inteiro duplicaria a função; uma linha igual é legítima
    if "\n" in novo and novo in texto:
        raise ErroFerramenta("ja_no_arquivo", caminho=relativo)
    imports: list[str] = []
    if caminho.suffix.lower() == ".py":
        imports, novo = importacoes.separar(novo)  # import no fim do arquivo não serve
    base = importacoes.juntar_no_topo(texto, imports)
    if not novo and base == texto:
        raise ErroFerramenta("ja_no_arquivo", caminho=relativo)
    if novo:
        base = base if not base or base.endswith("\n") else base + "\n"
        definicao = novo.startswith(("def ", "async def ", "class ", "@"))
        if base and definicao and caminho.suffix.lower() == ".py":
            base = base.rstrip("\n") + "\n\n\n"
        base = base + novo + "\n"
    if caminho.suffix.lower() == ".py":
        base = importacoes.completar(texto, base)
    return plano_de_edicao(caminho, relativo, (texto, fim, bom), base, NOME, "fer.acrescentado")
