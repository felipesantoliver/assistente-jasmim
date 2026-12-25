"""Trabalho e verificação: 3 tentativas; se não passar, desfaz e tenta outra abordagem."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from jasmim.config import ConfigTarefa
from jasmim.ferramentas import usar
from jasmim.i18n import t
from jasmim.nucleo import analises
from jasmim.nucleo.caderno import Observacao
from jasmim.nucleo.passo import Encerrar
from jasmim.nucleo.resultado import texto_da_parada
from jasmim.nucleo.tarefa import Tarefa
from jasmim.nucleo.verificador import Verificacao, Verificador
from jasmim.restauracao import Restauracao

# paradas em que outra abordagem, com o contador zerado, ainda pode resolver
REPETIVEIS = ("orcamento_chamadas", "repetida", "resposta_invalida")
MAX_ACHADOS = 2500


@dataclass
class Abordagem:
    estado: str
    texto: str
    verificacao: Verificacao | None = None


class Ciclo:
    def __init__(
        self,
        nova_tarefa: Callable[[], Tarefa],
        configuracao: str,
        verificador: Verificador,
        restauracao: Restauracao,
        cfg: ConfigTarefa,
    ) -> None:
        self.nova_tarefa = nova_tarefa
        self.configuracao = configuracao
        self.verificador = verificador
        self.restauracao = restauracao
        self.cfg = cfg
        self.tarefa = nova_tarefa()
        self.abordagens = 1
        self._ultima: tuple[dict[str, str], Verificacao] | None = None

    def _verificar(self) -> Verificacao | None:
        """None se nada mudou. Sem mudança desde a última, reaproveita o resultado."""
        if not self.restauracao.alterados():
            return None
        estado = self.restauracao.atual()
        if self._ultima is None or self._ultima[0] != estado:
            v = self.verificador.verificar(self.tarefa.ctx, self.restauracao)
            self._ultima = (estado, v)
        return self._ultima[1]

    def _tentar(self) -> Abordagem:
        tarefa, v = self.tarefa, None
        try:
            resumo = tarefa.principal(self.configuracao)
            for tentativa in range(1, self.cfg.max_tentativas + 1):
                v = self._verificar()
                if v is None or v.ok:
                    return Abordagem("concluida", resumo, v)
                if tentativa < self.cfg.max_tentativas:
                    passo = t(f"verificacao.{v.passo or 'testes'}")
                    rotulo = t("ctx.verificacao", passo=passo)
                    tarefa.caderno.anotar(Observacao(rotulo, v.resumo, False))
                    resumo = tarefa.reparar(self.configuracao)
            return Abordagem("verificacao_falhou", resumo, v)
        except Encerrar as fim:
            texto = texto_da_parada(fim)
            v = self._verificar()
            if v and not v.ok and fim.estado in REPETIVEIS:
                return Abordagem("verificacao_falhou", texto, v)
            return Abordagem(fim.estado, texto, v)

    def _achados(self, falha: Verificacao) -> str:
        """Amplia a busca por código: onde os nomes envolvidos aparecem no projeto."""
        ctx, mudancas = self.tarefa.ctx, self.restauracao
        definidos, _ = analises.nomes(ctx.projeto, mudancas.alterados(), mudancas.conteudo_antes)
        ctx.indice.atualizar()
        usos: dict[str, str] = {}
        for nome in sorted(n for n in definidos if not n.startswith("__")):
            for caminho, linha, _, texto in ctx.indice.buscar_referencias(nome, 20):
                usos[f"{caminho}:{linha}"] = f"{caminho}:{linha}: {texto.strip()[:120]}"
        return t(
            "ctx.abordagem",
            arquivos=", ".join(mudancas.alterados())[:300],
            falha=falha.resumo[:900],
            usos="\n".join(list(usos.values())[:25]) or t("ctx.nenhum"),
        )[:MAX_ACHADOS]

    def _pode_recomecar(self) -> bool:
        orcamento = self.tarefa.motor.orcamento
        sobra = orcamento.restante_s() > 0 and orcamento.restante_tokens() > 0
        return sobra and self.abordagens < self.cfg.max_abordagens

    def rodar(self) -> Abordagem:
        falha: Verificacao | None = None
        while True:
            r = self._tentar()
            # concluir sem mudar nada, depois de uma abordagem reprovada, não é sucesso
            if falha and r.verificacao is None and r.estado == "concluida":
                r = Abordagem("verificacao_falhou", r.texto, falha)
            if r.estado != "verificacao_falhou" or not self._pode_recomecar():
                return r
            falha = r.verificacao
            achados = self._achados(falha)
            try:
                self.restauracao.desfazer(forcar=True)  # só o que esta tarefa mudou
            except OSError:
                return r  # sem conseguir desfazer, não começa outra por cima
            motor = self.tarefa.motor
            motor.emissor.emitir("progresso", fase="tarefa", mensagem="tarefa.nova_abordagem")
            motor.orcamento.nova_abordagem()
            motor.por_papel.clear()
            self.abordagens += 1
            self._ultima = None
            self.tarefa = self.nova_tarefa()
            self.tarefa.caderno.achados = achados

    def explicar(self, r: Abordagem) -> str:
        """Depois da última abordagem: explica em linguagem simples e pergunta o que fazer."""
        ctx = self.tarefa.ctx
        passo = t(f"verificacao.{r.verificacao.passo or 'testes'}")
        texto = t("tarefa.explicacao", abordagens=self.abordagens, passo=passo)
        if not self.restauracao.alterados():
            return texto
        manter, desfazer, detalhes = t("op.manter"), t("op.desfazer"), t("op.detalhes")
        opcoes = [manter, desfazer, detalhes]
        while ctx.responder is not None:
            args = {"pergunta": t("tarefa.oferta"), "opcoes": opcoes, "texto_livre": False}
            resposta = usar(ctx, "perguntar_usuario", args)
            if not resposta.ok:
                break
            if resposta.texto.endswith(detalhes):
                motor = self.tarefa.motor
                motor.emissor.emitir(
                    "saida", texto=r.verificacao.resumo, fluxo="info", etapa_id=None
                )
                opcoes = [manter, desfazer]
                continue
            if resposta.texto.endswith(desfazer):
                self.restauracao.desfazer(forcar=True)
                return f"{texto}\n{t('tarefa.desfeito')}"
            break
        return f"{texto}\n{r.verificacao.resumo}"
