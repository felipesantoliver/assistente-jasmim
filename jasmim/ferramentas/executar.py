"""executar: roda um comando na pasta do projeto, em processo separado e isolado."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from jasmim.execucao import pacotes
from jasmim.execucao.processo import executar as rodar
from jasmim.ferramentas.base import EXECUCAO, Contexto, ErroFerramenta, Plano, Resultado
from jasmim.i18n import t
from jasmim.segredos import mascarar

NOME = "executar"
ACAO = EXECUCAO
ESQUEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["comando"],
    "properties": {
        # lista de argumentos, sem shell: ["python", "-m", "pytest", "-q"]
        "comando": {
            "type": "array",
            "items": {"type": "string", "maxLength": 4000},
            "minItems": 1,
            "maxItems": 64,
        },
        "tempo_s": {"type": "integer", "minimum": 1, "maximum": 600},
    },
}


def preparar(ctx: Contexto, args: dict[str, Any]) -> Plano:
    comando: list[str] = args["comando"]
    if not comando[0] or any("\x00" in a for a in comando):
        raise ErroFerramenta("comando_invalido")
    if pacotes.instala_pacotes(comando):
        raise ErroFerramenta("instalacao_recusada")
    if ctx.projeto in (Path.home().resolve(), Path(ctx.projeto.anchor)):
        raise ErroFerramenta("projeto_amplo", caminho=str(ctx.projeto))
    isolador = ctx.isolador()
    linha = subprocess.list2cmdline(comando)
    descricao = linha
    if not isolador.total:
        if not isolador.permitido:
            raise ErroFerramenta("sem_isolamento")
        descricao = f"{t('fer.aviso_parcial')}\n{linha}"
    limites = ctx.limites
    if "tempo_s" in args:
        limites = limites.com_tempo(min(args["tempo_s"], limites.tempo_s))

    def aplicar(etapa: str) -> Resultado:
        try:
            r = rodar(isolador, comando, ctx.projeto, limites, python=ctx.python)
        except OSError as erro:
            raise ErroFerramenta("nao_iniciou", motivo=str(erro)) from erro
        for fluxo, texto in (("stdout", r.saida), ("stderr", r.erros)):
            if texto:
                ctx.emissor.emitir("saida", etapa_id=etapa, texto=mascarar(texto), fluxo=fluxo)
        partes = [t("fer.codigo_saida", codigo=r.codigo, duracao=round(r.duracao_s, 1))]
        if r.motivo:
            partes.append(t(f"fer.parou_{r.motivo}"))
        if r.saida:
            partes.append("stdout:\n" + mascarar(r.saida))
        if r.erros:
            partes.append("stderr:\n" + mascarar(r.erros))
        ok = r.codigo == 0 and not r.motivo
        codigo = None if ok else r.motivo or "saida_diferente_de_zero"
        return Resultado(ok, "\n".join(partes), codigo_erro=codigo)

    return Plano(
        aplicar=aplicar,
        descricao=descricao,
        comando=linha,
        confirmacao="executar" if isolador.total else "executar_sem_isolamento",
        forcar_confirmacao=not isolador.total,
    )
