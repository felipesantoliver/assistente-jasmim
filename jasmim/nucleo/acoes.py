"""Executa as chamadas de ferramenta de uma ação e anota as observações no caderno."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from jasmim.ferramentas import Contexto, usar
from jasmim.i18n import t
from jasmim.nucleo import orfas
from jasmim.nucleo.caderno import Caderno, Observacao
from jasmim.nucleo.esquemas import CONSULTAS
from jasmim.nucleo.orcamento import Repeticao

GRAVAM = ("criar_arquivo", "substituir_trecho", "acrescentar_ao_arquivo", "renomear")


@dataclass
class Efeitos:
    executadas: int = 0
    repetidas: int = 0
    linhas_alteradas: int = 0
    diffs: list[str] = field(default_factory=list)


def rotulo(nome: str, args: dict[str, Any]) -> str:
    """'ver {"caminho": "a.py"}', sem despejar o conteúdo dos argumentos longos."""
    curtos = {k: v[:40] + "…" if isinstance(v, str) and len(v) > 60 else v for k, v in args.items()}
    return f"{nome} {json.dumps(curtos, ensure_ascii=False)}"


def _linhas_do_diff(diff: str) -> int:
    return sum(
        1
        for linha in diff.split("\n")
        if linha[:1] in "+-" and not linha.startswith(("+++", "---"))
    )


def _marcar_desatualizadas(caderno: Caderno, caminho: str) -> None:
    alvo = f'"caminho": {json.dumps(caminho, ensure_ascii=False)}'
    marca = t("ctx.desatualizada")
    for obs in caderno.observacoes:
        if obs.rotulo.startswith("ver ") and alvo in obs.rotulo and marca not in obs.rotulo:
            obs.rotulo += f" {marca}"


def aplicar(
    ctx: Contexto, caderno: Caderno, repeticao: Repeticao, chamadas: list[dict[str, Any]]
) -> Efeitos:
    """Roda em ordem. Se uma ação (não consulta) falhar, as seguintes não rodam."""
    efeitos = Efeitos()
    parar = False
    for chamada in chamadas:
        nome, args = chamada["ferramenta"], chamada["args"]
        titulo = rotulo(nome, args)
        assinatura = repeticao.assinatura(nome, args)
        if parar:
            caderno.anotar(Observacao(titulo, t("ctx.pulada"), False))
            continue
        # só bloqueia se o resultado anterior ainda estiver inteiro no prompt
        if repeticao.repetida(assinatura) and (
            nome not in CONSULTAS or caderno.visivel(assinatura)
        ):
            caderno.anotar(Observacao(titulo, t("ctx.repetida"), False))
            efeitos.repetidas += 1
            continue
        caminho = str(args.get("caminho", ""))
        antes = orfas.definidos(ctx, caminho) if nome in GRAVAM else set()
        resultado = usar(ctx, nome, args)
        efeitos.executadas += 1
        if nome == "executar":
            linha = " ".join(args.get("comando", []))[:200]
            caderno.comando_falhou = "" if resultado.ok else linha
        caderno.anotar(Observacao(titulo, resultado.texto, resultado.ok, assinatura))
        repeticao.registrar(assinatura)
        if resultado.ok and nome in GRAVAM:
            repeticao.mudou()
            caderno.removidos |= antes - orfas.definidos(ctx, caminho)
            # renomear mexe em vários arquivos: os nomes vêm do diff
            mudados = (
                [caminho] if caminho else re.findall(r"^\+\+\+ b/(.+?)$", resultado.diff, re.M)
            )
            for mudado in mudados:
                caderno.tocar(mudado)
                _marcar_desatualizadas(caderno, mudado)
            if nome == "criar_arquivo":
                efeitos.linhas_alteradas += args["conteudo"].count("\n") + 1
                efeitos.diffs.append(f"+++ {caminho}\n{resultado.diff}")
            else:
                efeitos.linhas_alteradas += _linhas_do_diff(resultado.diff or "")
                efeitos.diffs.append(resultado.diff or "")
        if not resultado.ok and nome not in CONSULTAS:
            parar = True
    return efeitos
