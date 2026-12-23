"""buscar: texto, símbolo, referências ou testes, pelo índice. No máximo 80 linhas."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any

from jasmim.ferramentas.base import (
    LEITURA,
    MAX_COLUNAS,
    MAX_LINHAS,
    Contexto,
    Plano,
    Resultado,
    cortar,
)
from jasmim.i18n import t
from jasmim.segredos import mascarar

NOME = "buscar"
ACAO = LEITURA
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["consulta"],
    "properties": {
        "consulta": {"type": "string", "minLength": 1, "maxLength": 200},
        "modo": {"enum": ["texto", "simbolo", "referencias", "testes"]},
        "limite": {"type": "integer", "minimum": 1, "maximum": MAX_LINHAS},
    },
}


def _eh_teste(caminho: str) -> bool:
    p = PurePosixPath(caminho)
    em_pasta = any(parte in ("tests", "test", "testes") for parte in p.parts[:-1])
    return em_pasta or p.name.startswith("test_") or p.stem.endswith("_test")


def _linha(caminho: str, numero: int, texto: str) -> str:
    return f"{caminho}:{numero}: {texto.strip()[:MAX_COLUNAS]}"


def _buscar(ctx: Contexto, consulta: str, modo: str, limite: int) -> str:
    indice = ctx.indice
    indice.atualizar()
    if modo == "simbolo":
        achados = [
            f"{c}:{i}-{f}: {assinatura}"
            for c, i, f, _, assinatura in indice.buscar_simbolos(consulta, limite + 1)
        ]
    elif modo == "referencias":
        achados = [
            _linha(c, n, x) for c, n, _, x in indice.buscar_referencias(consulta, limite + 1)
        ]
    elif modo == "testes":
        linhas = indice.buscar_texto(consulta, 2000)
        achados = [_linha(*item) for item in linhas if _eh_teste(item[0])][: limite + 1]
    else:
        achados = [_linha(*item) for item in indice.buscar_texto(consulta, limite + 1)]
    if not achados:
        return t("fer.nada_achado", consulta=consulta)
    if len(achados) > limite:
        achados[limite:] = [t("fer.mais_itens")]
    return "\n".join(achados)


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    consulta, modo = args["consulta"], args.get("modo", "texto")
    limite = args.get("limite", 40)
    return Plano(
        aplicar=lambda _: Resultado(True, cortar(mascarar(_buscar(ctx, consulta, modo, limite)))),
        comando=f"{modo}: {consulta}",
    )
