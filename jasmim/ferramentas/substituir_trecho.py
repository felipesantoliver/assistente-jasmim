"""substituir_trecho: troca um trecho único e exato; devolve o diff."""

from __future__ import annotations

import difflib
import os
from typing import Any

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
    if antigo == novo:
        raise ErroFerramenta("sem_mudanca")
    resultado = texto.replace(antigo, novo, 1)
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
        return Resultado(True, t("fer.substituido", caminho=relativo) + "\n" + visivel, diff=diff)

    return Plano(
        aplicar=aplicar,
        descricao=cortar(mascarar(diff)),
        comando=relativo,
        confirmacao="substituir_trecho",
        alvos=(relativo,),
    )
