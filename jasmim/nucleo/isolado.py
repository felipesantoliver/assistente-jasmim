"""Roda os comandos da verificação pelo mesmo executor isolado da ferramenta `executar`.

Com isolamento total, uma confirmação por tarefa (nenhuma no automático). Sem ele, cada
comando é confirmado (decisão 32).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from jasmim.config import Config
from jasmim.erros import ErroFerramenta
from jasmim.execucao.processo import Execucao, Limites, executar
from jasmim.ferramentas.base import EXECUCAO, Contexto, Plano
from jasmim.i18n import t

SAIDA_MAXIMA = 200_000  # os resultados do ruff e do pytest são lidos inteiros pelo código


class Indisponivel(Exception):
    """O comando não pôde rodar. Não é erro do código nem sucesso."""


class Isolado:
    def __init__(self, cfg: Config, ctx: Contexto) -> None:
        self.ctx = ctx
        self.limites = Limites(cfg.verificacao.tempo_s, cfg.execucao.memoria_mib, SAIDA_MAXIMA)
        self._autorizado = False
        self._recusado = False

    def _autorizar(self, comando: list[str], etapa: str, total: bool) -> None:
        if total and (self._autorizado or self.ctx.permissoes.nivel == "automatico"):
            return
        linha = subprocess.list2cmdline(comando)
        aviso = "verificacao.confirmar" if total else "fer.aviso_parcial"
        plano = Plano(
            aplicar=None,  # type: ignore[arg-type]  # só pede a permissão
            descricao=f"{t(aviso)}\n{linha}",
            confirmacao="verificar" if total else "executar_sem_isolamento",
            forcar_confirmacao=not total,
        )
        try:
            self.ctx.permissoes.autorizar(self.ctx.emissor, etapa, EXECUCAO, plano)
        except ErroFerramenta as erro:
            self._recusado = True
            raise Indisponivel(t(f"erro.fer_{erro.codigo}", **erro.params)) from erro
        self._autorizado = True

    def rodar(self, comando: list[str], etapa: str) -> Execucao:
        if self._recusado:
            raise Indisponivel(t("erro.fer_recusado"))
        projeto = self.ctx.projeto
        if projeto in (Path.home().resolve(), Path(projeto.anchor)):
            raise Indisponivel(t("erro.fer_projeto_amplo", caminho=str(projeto)))
        try:
            isolador = self.ctx.isolador()
        except ErroFerramenta as erro:
            raise Indisponivel(t(f"erro.fer_{erro.codigo}", **erro.params)) from erro
        if not isolador.permitido:
            raise Indisponivel(t("erro.fer_sem_isolamento"))
        self._autorizar(comando, etapa, isolador.total)
        try:
            return executar(isolador, comando, projeto, self.limites, python=self.ctx.python)
        except OSError as erro:
            raise Indisponivel(t("erro.fer_nao_iniciou", motivo=str(erro))) from erro
