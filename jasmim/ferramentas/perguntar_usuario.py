"""perguntar_usuario: pergunta com botões; a resposta vem de uma função injetada."""

from __future__ import annotations

from typing import Any

from jasmim.ferramentas.base import LEITURA, Contexto, ErroFerramenta, Plano, Resultado
from jasmim.i18n import t

NOME = "perguntar_usuario"
ACAO = LEITURA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["pergunta", "opcoes"],
    "properties": {
        "pergunta": {"type": "string", "minLength": 1, "maxLength": 500},
        "opcoes": {
            "type": "array",
            "items": {"type": "string", "minLength": 1, "maxLength": 100},
            "minItems": 2,
            "maxItems": 4,
            "uniqueItems": True,
        },
        "texto_livre": {"type": "boolean"},
    },
}


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    if ctx.responder is None:
        raise ErroFerramenta("sem_resposta")

    def aplicar(etapa: str) -> Resultado:
        pergunta = {
            "id": etapa,
            "pergunta": args["pergunta"],
            "opcoes": list(args["opcoes"]),
            "texto_livre": args.get("texto_livre", True),
        }
        ctx.emissor.emitir("pergunta", etapa_id=etapa, **pergunta)
        resposta = ctx.responder(pergunta).strip()
        if not resposta or (not pergunta["texto_livre"] and resposta not in pergunta["opcoes"]):
            raise ErroFerramenta("sem_resposta")
        return Resultado(True, t("fer.resposta", resposta=resposta[:1000]))

    return Plano(aplicar=aplicar)
