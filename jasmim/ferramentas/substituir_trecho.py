"""substituir_trecho: troca um trecho único e exato; devolve o diff."""

from __future__ import annotations

import difflib
import os
from pathlib import Path
from typing import Any

from jasmim.ferramentas import importacoes
from jasmim.ferramentas.base import ESCRITA, Contexto, ErroFerramenta, Plano, Resultado, cortar
from jasmim.ferramentas.caminhos import ler_texto, resolver
from jasmim.i18n import t
from jasmim.segredos import mascarar

NOME = "substituir_trecho"
ACAO = ESCRITA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["caminho", "antigo", "novo"],
    "properties": {
        "caminho": {"type": "string", "minLength": 1, "maxLength": 500},
        "antigo": {"type": "string", "minLength": 1, "maxLength": 20_000},
        "novo": {"type": "string", "maxLength": 20_000},
    },
}


def _de_nome(c: str) -> bool:
    return c.isalnum() or c == "_"


def _corta_nome(texto: str, trecho: str) -> bool:
    """O trecho começa ou termina no meio de um nome ou número (ler_arq em ler_arquivo)."""
    inicio = texto.find(trecho)
    fim = inicio + len(trecho)
    return (inicio > 0 and _de_nome(texto[inicio - 1]) and _de_nome(trecho[0])) or (
        fim < len(texto) and _de_nome(texto[fim]) and _de_nome(trecho[-1])
    )


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    caminho, relativo = resolver(ctx.projeto, args["caminho"], escrita=True)
    texto, fim, bom = ler_texto(caminho, relativo)
    antigo = args["antigo"].replace("\r\n", "\n")
    novo = args["novo"].replace("\r\n", "\n")
    ocorrencias = texto.count(antigo)
    if ocorrencias == 0:
        raise ErroFerramenta("trecho_nao_achado", caminho=relativo)
    if ocorrencias > 1 or texto.find(antigo, texto.find(antigo) + 1) != -1:
        raise ErroFerramenta("trecho_repetido", caminho=relativo, vezes=max(ocorrencias, 2))
    if _corta_nome(texto, antigo):
        raise ErroFerramenta("trecho_corta_nome", caminho=relativo)
    if antigo == novo:
        raise ErroFerramenta("sem_mudanca")
    resultado = texto.replace(antigo, novo, 1)
    if caminho.suffix.lower() == ".py":
        resultado = importacoes.completar(texto, resultado)
    return plano_de_edicao(caminho, relativo, (texto, fim, bom), resultado, NOME, "fer.substituido")


def plano_de_edicao(
    caminho: Path,
    relativo: str,
    lido: tuple[str, str, bool],
    resultado: str,
    acao: str,
    mensagem: str,
) -> Plano:
    """Plano que troca o texto de um arquivo existente, com o diff e a gravação atômica."""
    texto, fim, bom = lido
    diff = "".join(
        difflib.unified_diff(
            texto.splitlines(keepends=True),
            resultado.splitlines(keepends=True),
            f"a/{relativo}",
            f"b/{relativo}",
        )
    )

    def aplicar(_: str) -> Resultado:
        if ler_texto(caminho, relativo)[0] != texto:
            raise ErroFerramenta("arquivo_mudou", caminho=relativo)
        dados = resultado.replace("\n", fim).encode("utf-8")  # mantém CRLF e BOM
        temporario = caminho.with_name(caminho.name + ".jasmim-tmp")
        temporario.write_bytes((b"\xef\xbb\xbf" if bom else b"") + dados)
        os.chmod(temporario, caminho.stat().st_mode)
        os.replace(temporario, caminho)
        visivel = cortar(mascarar(diff), 4000)
        return Resultado(True, t(mensagem, caminho=relativo) + "\n" + visivel, diff=diff)

    return Plano(
        aplicar=aplicar,
        descricao=cortar(mascarar(diff)),
        comando=relativo,
        confirmacao=acao,
        alvos=(relativo,),
    )
