"""Verificação automática: sintaxe, ruff, testes relacionados, suíte, fumaça e impacto.

Para no primeiro passo que falhar. Só falha nova reprova: o que já falhava antes da tarefa
(conferido numa cópia do estado anterior) vira nota.
"""

from __future__ import annotations

import sqlite3
import time
from collections import Counter

from jasmim.ferramentas.base import Contexto
from jasmim.i18n import t
from jasmim.indice import ignorar
from jasmim.nucleo import analises, orfas
from jasmim.nucleo.rodador import Recusado, Rodador
from jasmim.nucleo.verificador import Verificacao
from jasmim.restauracao import Restauracao
from jasmim.segredos import mascarar

MAX_RESUMO = 1800
RUFF = ["python", "-m", "ruff", "check", "--no-cache", "--no-fix", "--output-format=concise"]
PYTEST = ["python", "-m", "pytest", "-q", "-rfE"]


class _Falhou(Exception):
    def __init__(self, detalhe: str) -> None:
        super().__init__(detalhe)
        self.detalhe = detalhe


class _Rodada:
    """Os passos de uma verificação."""

    def __init__(
        self, ctx: Contexto, mudancas: Restauracao, tempo_s: float, fumaca: list[str] | None
    ) -> None:
        self.ctx = ctx
        self.mudancas = mudancas
        self.fumaca_cmd = fumaca
        self.rodador = Rodador(ctx, mudancas, tempo_s)
        self.arquivos = mudancas.alterados()
        self.notas: list[str] = []

    def nota(self, chave: str, **params) -> None:
        texto = t(chave, **params)
        if texto not in self.notas:
            self.notas.append(texto)

    def _existentes(self, sufixo: str) -> list[str]:
        return [a for a in self.arquivos if a.endswith(sufixo) and (self.ctx.projeto / a).is_file()]

    def sintaxe(self) -> None:
        erros = analises.sintaxe(self.ctx.projeto, self.arquivos, self.mudancas.conteudo_antes)
        if erros:
            raise _Falhou("\n".join(erros))

    def ruff(self) -> None:
        arquivos = self._existentes(".py")
        if not arquivos:
            return
        ruff = [*RUFF, *analises.opcoes_ruff(self.ctx.projeto)]
        r = self.rodador.rodar(ruff + arquivos)
        if r.codigo == 0:
            return
        if "No module named ruff" in r.erros:
            self.nota("verif.nota_sem_ruff")
            return
        velhos = [a for a in arquivos if self.mudancas.conteudo_antes(a) is not None]
        antes: Counter = Counter()
        codigo_antes = 0
        if velhos:
            b = self.rodador.rodar(ruff + velhos, na_base=True)
            antes, codigo_antes = analises.falhas_ruff(b.saida), b.codigo
        novas = analises.falhas_ruff(r.saida) - antes
        if novas:
            raise _Falhou("\n".join(sorted(novas)[:15]))
        # código 2: o ruff não rodou (configuração inválida, por exemplo)
        if r.codigo != 1 and codigo_antes != r.codigo:
            raise _Falhou(r.erros[-800:] or r.saida[-800:])
        self.nota("verif.nota_ja_falhava", passo="ruff")

    def _pytest(self, arquivos: list[str]) -> None:
        r = self.rodador.rodar(PYTEST + arquivos)
        if "No module named pytest" in r.erros:
            self.nota("verif.nota_sem_pytest")
            return
        falhas = analises.falhas_pytest(r.saida, r.codigo)
        if r.motivo:
            falhas = Counter([t(f"fer.parou_{r.motivo}")])
        if not falhas:
            return
        # na base, um teste novo não existe: só roda os que já existiam
        velhos = [a for a in arquivos if (self.rodador.base() / a).is_file()]
        antes: Counter = Counter()
        if velhos or not arquivos:
            b = self.rodador.rodar(PYTEST + velhos, na_base=True)
            antes = analises.falhas_pytest(b.saida, b.codigo)
            if b.motivo:
                antes = Counter([t(f"fer.parou_{b.motivo}")])
        novas = falhas - antes
        # sem nenhum FAILED/ERROR nas duas execuções, o pytest quebrou: não dá para comparar
        if not r.motivo and analises.sem_resultado(r.saida, r.codigo) and not novas:
            self.nota("verif.nota_pytest_nao_rodou")
            return
        if novas:
            lista = "\n".join(f"FAILED {f}" for f in sorted(novas)[:10])
            raise _Falhou(f"{lista}\n{analises.resumir_pytest(r.saida)}")
        self.nota("verif.nota_ja_falhava", passo="pytest")

    def _testes(self) -> list[str]:
        return [
            r
            for r, _, pasta in ignorar.percorrer(self.ctx.projeto)
            if not pasta and analises.eh_teste(r)
        ]

    def testes_relacionados(self) -> None:
        testes = self._testes()
        definidos, _ = analises.nomes(self.ctx.projeto, self.arquivos, self.mudancas.conteudo_antes)
        escolhidos = analises.relacionados(self.ctx.indice, testes, self.arquivos, definidos)
        if escolhidos and len(escolhidos) < len(testes):  # se são todos, a suíte cobre
            self._pytest(escolhidos)

    def testes(self) -> None:
        if not self._testes():
            self.nota("verif.nota_sem_testes")
            return
        self._pytest([])

    def fumaca(self) -> None:
        if not self.fumaca_cmd:
            return
        r = self.rodador.rodar(self.fumaca_cmd)
        if r.codigo == 0 and not r.motivo:
            return
        b = self.rodador.rodar(self.fumaca_cmd, na_base=True)
        if b.codigo != 0 or b.motivo:
            self.nota("verif.nota_ja_falhava", passo=t("verificacao.fumaca"))
            return
        raise _Falhou(f"{t('fer.codigo_saida', codigo=r.codigo, duracao=round(r.duracao_s, 1))}\n"
                      f"{(r.erros or r.saida)[-1200:]}")  # fmt: skip

    def impacto(self) -> None:
        _, removidos = analises.nomes(self.ctx.projeto, self.arquivos, self.mudancas.conteudo_antes)
        usos = orfas.usos(self.ctx, removidos)
        if usos:
            raise _Falhou(t("ctx.orfas", usos="\n".join(usos)))

    def passo(self, nome: str) -> str | None:
        """Roda um passo com os eventos dele; devolve o detalhe se falhar."""
        etapa = self.rodador.etapa = self.ctx.nova_etapa()
        self.ctx.emissor.emitir("etapa_iniciada", etapa_id=etapa, titulo=f"verificacao.{nome}")
        inicio = time.monotonic()
        estado, detalhe = "erro", None
        try:
            getattr(self, nome)()
            estado = "ok"
        except Recusado as motivo:
            self.nota(motivo.nota)
            estado = "ok"
        except _Falhou as erro:
            detalhe = erro.detalhe
        except (OSError, sqlite3.Error) as erro:
            detalhe = str(erro)
        finally:
            self.ctx.emissor.emitir(
                "etapa_concluida",
                etapa_id=etapa,
                estado=estado,
                duracao_s=time.monotonic() - inicio,
            )
        return detalhe


PASSOS = ("sintaxe", "ruff", "testes_relacionados", "testes", "fumaca", "impacto")


class VerificadorReal:
    def __init__(self, tempo_s: float = 120.0, fumaca: list[str] | None = None) -> None:
        self.tempo_s = tempo_s
        self.fumaca = fumaca

    def verificar(self, ctx: Contexto, mudancas: Restauracao) -> Verificacao:
        rodada = _Rodada(ctx, mudancas, self.tempo_s, self.fumaca)
        try:
            for nome in PASSOS:
                detalhe = rodada.passo(nome)
                if detalhe is not None:
                    rotulo = t(f"verificacao.{nome}")
                    resumo = t("verif.falha", passo=rotulo, detalhe=mascarar(detalhe))
                    return Verificacao(False, resumo[:MAX_RESUMO], nome, tuple(rodada.notas))
            return Verificacao(True, notas=tuple(rodada.notas))
        finally:
            rodada.rodador.limpar()
