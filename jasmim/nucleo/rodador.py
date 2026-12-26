"""Executa os comandos da verificação pelo isolador, com permissão e linha de base.

Testes e linter rodam código do projeto, inclusive o que o modelo acabou de escrever: passam
pelas mesmas regras da ferramenta `executar`.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from jasmim.erros import ErroFerramenta
from jasmim.execucao.processo import Execucao, Limites, executar
from jasmim.ferramentas.base import EXECUCAO, Contexto, Plano
from jasmim.i18n import t
from jasmim.indice import ignorar
from jasmim.restauracao import Restauracao
from jasmim.segredos import eh_segredo, mascarar

SAIDA_MAXIMA = 40_000  # a análise precisa do resumo do pytest inteiro


class Recusado(Exception):
    """A verificação não pode executar; `nota` é a chave i18n do motivo."""

    def __init__(self, nota: str) -> None:
        super().__init__(nota)
        self.nota = nota


class Rodador:
    """Uma instância por verificação: pede permissão uma vez e reaproveita a linha de base."""

    def __init__(self, ctx: Contexto, mudancas: Restauracao, tempo_s: float) -> None:
        self.ctx = ctx
        self.mudancas = mudancas
        self.limites = Limites(tempo_s, ctx.limites.memoria_mib, SAIDA_MAXIMA)
        self._autorizado = False
        self._recusa: str | None = None
        self._base: Path | None = None
        self.etapa = ""

    def _autorizar(self) -> None:
        if self._recusa:
            raise Recusado(self._recusa)
        if self._autorizado:
            return
        try:
            isolador = self.ctx.isolador()
            if not isolador.total and not isolador.permitido:
                raise ErroFerramenta("sem_isolamento")
            descricao = t("verif.pedido")
            if not isolador.total:
                descricao = f"{t('fer.aviso_parcial')}\n{descricao}"
            plano = Plano(
                aplicar=None,
                descricao=descricao,
                confirmacao="verificar" if isolador.total else "verificar_sem_isolamento",
                forcar_confirmacao=not isolador.total,
            )
            self.ctx.permissoes.autorizar(self.ctx.emissor, self.etapa, EXECUCAO, plano)
        except ErroFerramenta as erro:
            conhecido = erro.codigo in ("recusado", "so_leitura")
            self._recusa = "verif.nota_recusada" if conhecido else "verif.nota_sem_executor"
            raise Recusado(self._recusa) from erro
        self._autorizado = True

    def rodar(self, comando: list[str], *, na_base: bool = False) -> Execucao:
        self._autorizar()
        pasta = self.base() if na_base else self.ctx.projeto
        try:
            r = executar(self.ctx.isolador(), comando, pasta, self.limites, python=self.ctx.python)
        except OSError as erro:
            raise Recusado("verif.nota_nao_iniciou") from erro
        if not na_base:
            for fluxo, texto in (("stdout", r.saida), ("stderr", r.erros)):
                if texto:
                    self.ctx.emissor.emitir(
                        "saida", etapa_id=self.etapa, texto=mascarar(texto)[-4000:], fluxo=fluxo
                    )
        return r

    def base(self) -> Path:
        """Cópia do projeto no estado anterior à tarefa, criada só quando algo falha."""
        if self._base is None:
            destino = Path(tempfile.mkdtemp(prefix="jasmim-base-")).resolve()
            projeto = self.ctx.projeto
            dados = self.mudancas.raiz_dados.resolve()

            def pular(pasta: str, nomes: list[str]) -> list[str]:
                fora = []
                for nome in nomes:
                    caminho = Path(pasta) / nome
                    pesada = nome in ignorar.PASTAS_IGNORADAS or ignorar.eh_ambiente_virtual(
                        caminho
                    )
                    segredo = eh_segredo(caminho.relative_to(projeto).as_posix())
                    if pesada or segredo or caminho.is_symlink() or caminho.resolve() == dados:
                        fora.append(nome)
                return fora

            self._base = destino
            shutil.copytree(projeto, destino, ignore=pular, dirs_exist_ok=True)
            self.mudancas.reverter_em(destino)
        return self._base

    def limpar(self) -> None:
        if self._base is not None:
            shutil.rmtree(self._base, ignore_errors=True)
            self._base = None
