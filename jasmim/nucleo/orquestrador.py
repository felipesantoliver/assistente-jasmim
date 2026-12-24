"""Modo Oficina: o código decide a próxima chamada; o modelo só escolhe a ação.

A: um agente único. B: planejador ou explorador quando o código acha preciso, editor e, em
mudança grande, revisor. Laço: escolher ação, executar, observar, repetir até concluir ou
estourar o orçamento.
"""

from __future__ import annotations

from typing import Any

from jasmim.config import Config
from jasmim.ferramentas import Contexto, usar
from jasmim.i18n import t
from jasmim.nucleo import acoes, heuristicas, orfas
from jasmim.nucleo.caderno import Caderno, Observacao
from jasmim.nucleo.cliente import Amostragem, ClienteLlama
from jasmim.nucleo.orcamento import Orcamento, Repeticao
from jasmim.nucleo.papeis import (
    AGENTE,
    CONFIGURACOES,
    EDITOR,
    EXPLORADOR,
    PLANEJADOR,
    REVISOR,
    Papel,
    modo_oficina,
)
from jasmim.nucleo.passo import Encerrar, Motor
from jasmim.nucleo.prompts import Prompts, variaveis
from jasmim.nucleo.resultado import ResultadoTarefa, publicar, texto_da_parada
from jasmim.nucleo.verificador import Verificador, VerificadorNulo


def amostragem_da_config(cfg: Config) -> Amostragem:
    a = cfg.amostragem
    return Amostragem(a.temperatura, a.top_p, a.top_k, a.presence_penalty)


class _Tarefa:
    """Estado de uma execução: caderno, repetições e o motor das chamadas."""

    def __init__(self, motor: Motor, ctx: Contexto, pedido: str) -> None:
        self.motor = motor
        self.ctx = ctx
        self.caderno = Caderno(pedido)
        self.repeticao = Repeticao()
        self.linhas = 0
        self.diffs: list[str] = []
        self._so_repetidas = 0
        self._cobrado = False

    def pendencias(self) -> str:
        """Usos de nomes removidos que sobraram no projeto, um por linha."""
        return "\n".join(orfas.usos(self.ctx, self.caderno.removidos))

    def _ferramentas(self, chamadas: list[dict[str, Any]]) -> str:
        efeitos = acoes.aplicar(self.ctx, self.caderno, self.repeticao, chamadas)
        self.linhas += efeitos.linhas_alteradas
        self.diffs += efeitos.diffs
        if efeitos.executadas:
            self._so_repetidas = 0
            return ""
        self._so_repetidas += 1
        if self._so_repetidas >= 2:
            raise Encerrar("repetida")
        return t("ctx.repetida")

    def _perguntar(self, acao: dict[str, Any]) -> str:
        args = {"pergunta": acao["pergunta"], "opcoes": acao["opcoes"]}
        texto = acao["pergunta"] + "".join(f"\n- {o}" for o in acao["opcoes"])
        if self.ctx.responder is None:
            raise Encerrar("pergunta", texto)
        assinatura = self.repeticao.assinatura("perguntar", args)
        if self.repeticao.repetida(assinatura):
            raise Encerrar("repetida")
        resultado = usar(self.ctx, "perguntar_usuario", args)
        if not resultado.ok:
            raise Encerrar("sem_resposta", texto)
        self.repeticao.registrar(assinatura)
        rotulo = t("ctx.pergunta", pergunta=acao["pergunta"])
        self.caderno.anotar(Observacao(rotulo, resultado.texto, True, assinatura))
        return ""

    def rodar(self, papel: Papel) -> dict[str, Any]:
        """Laço de um papel até a ação que o encerra (concluir, plano ou achados)."""
        aviso = ""
        while True:
            acao = self.motor.decidir(papel, self.caderno, aviso=aviso)
            tipo = acao["acao"]
            if tipo in ("plano", "achados"):
                return acao
            if tipo == "concluir":
                # recusa uma vez a conclusão que deixaria o projeto quebrado
                usos = "" if self._cobrado else self.pendencias()
                if not usos:
                    return acao
                self._cobrado = True
                aviso = t("ctx.orfas", usos=usos)
                continue
            if tipo == "perguntar":
                aviso = self._perguntar(acao)
            else:
                aviso = self._ferramentas(acao.get("consultas") or acao["chamadas"])
            self.caderno.gravar(self.ctx.projeto)

    def configuracao_b(self) -> str:
        projeto, pedido = self.ctx.projeto, self.caderno.objetivo
        if heuristicas.precisa_planejar(projeto, pedido):
            self.caderno.plano = self.rodar(PLANEJADOR)["passos"]
        elif not heuristicas.alvo_claro(projeto, pedido):
            self.caderno.achados = self.rodar(EXPLORADOR)["resumo"]
        resumo = self.rodar(EDITOR)["resumo"]
        if heuristicas.mudanca_grande(self.caderno.arquivos, self.linhas):
            diff = "\n".join(self.diffs)[:6000]
            self.caderno.anotar(Observacao(t("ctx.alteracoes"), diff, True))
            try:
                resumo = self.rodar(REVISOR)["resumo"]
            except Encerrar as fim:  # sem orçamento para revisar: o trabalho já está feito
                resumo = f"{resumo}\n{t('tarefa.sem_revisao', motivo=fim.estado)}"
        return resumo


def executar_tarefa(
    cliente: ClienteLlama,
    cfg: Config,
    ctx: Contexto,
    pedido: str,
    *,
    configuracao: str = "A",
    verificador: Verificador | None = None,
    pensar_planejador: bool = False,
) -> ResultadoTarefa:
    """Roda um pedido no modo Oficina e devolve o estado, o texto final e o consumo."""
    if configuracao not in CONFIGURACOES:
        raise ValueError(f"configuração desconhecida: {configuracao}")
    modo = modo_oficina(cfg.tarefa)
    orcamento = Orcamento(modo.max_chamadas, cfg.tarefa.tempo_s, cfg.tarefa.tokens_saida_total)
    motor = Motor(
        cliente,
        Prompts(variaveis(cfg)),
        orcamento,
        modo,
        cfg.tarefa,
        amostragem=amostragem_da_config(cfg),
        emissor=ctx.emissor,
        pensar_planejador=pensar_planejador,
    )
    tarefa = _Tarefa(motor, ctx, pedido)
    confirmar, responder = ctx.permissoes.confirmar, ctx.responder
    ctx.permissoes.confirmar = orcamento.pausando(confirmar)
    ctx.responder = orcamento.pausando(responder)
    try:
        em_a = configuracao == "A"
        texto = tarefa.rodar(AGENTE)["resumo"] if em_a else tarefa.configuracao_b()
        estado = "concluida"
        if tarefa.caderno.arquivos:
            checagem = (verificador or VerificadorNulo()).verificar(ctx, tarefa.caderno.arquivos)
            if not checagem.ok:
                estado, texto = "verificacao_falhou", f"{texto}\n{checagem.resumo}"
    except Encerrar as fim:
        estado, texto = fim.estado, texto_da_parada(fim)
    try:
        usos = tarefa.pendencias()
        if usos:
            if estado == "concluida":
                estado = "verificacao_falhou"
            texto = f"{texto}\n{t('tarefa.orfas', usos=usos)}"
    finally:
        ctx.permissoes.confirmar, ctx.responder = confirmar, responder
        tarefa.caderno.gravar(ctx.projeto)
    return publicar(
        ctx.emissor,
        orcamento,
        estado=estado,
        texto=texto,
        modo=modo.nome,
        arquivos=tarefa.caderno.arquivos,
        trilha=motor.trilha,
    )
