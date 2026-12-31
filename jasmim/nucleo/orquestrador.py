"""Modo Oficina: o código decide a próxima chamada; o modelo só escolhe a ação.

A: um agente único. B: planejador ou explorador quando o código acha preciso, editor e, em
mudança grande, revisor. Laço: escolher ação, executar, observar, repetir até concluir ou
estourar o orçamento. Depois de concluir, o que mudou é verificado (correcao.py).
"""

from __future__ import annotations

from typing import Any

from jasmim.config import Config
from jasmim.ferramentas import Contexto, usar
from jasmim.i18n import t
from jasmim.nucleo import acoes, correcao, heuristicas, orfas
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
from jasmim.nucleo.verificacao import Verificador, VerificadorProjeto
from jasmim.restauracao import ErroRestauracao, Restaurador, criar


def amostragem_da_config(cfg: Config) -> Amostragem:
    a = cfg.amostragem
    return Amostragem(a.temperatura, a.top_p, a.top_k, a.presence_penalty)


MUDAM_O_PROJETO = ("criar_arquivo", "substituir_trecho", "executar")


class Tarefa:
    """Estado de uma execução: caderno, repetições e o motor das chamadas."""

    def __init__(
        self,
        motor: Motor,
        ctx: Contexto,
        pedido: str,
        verificador: Verificador,
        restaurador: Restaurador,
    ) -> None:
        self.motor = motor
        self.ctx = ctx
        self.verificador = verificador
        self.restaurador = restaurador
        self._zerar(pedido)

    def _zerar(self, pedido: str) -> None:
        self.caderno = Caderno(pedido)
        self.repeticao = Repeticao()
        self.linhas = 0
        self.diffs: list[str] = []
        self._so_repetidas = 0

    def reiniciar(self, erro: str) -> None:
        """Abordagem nova, com os arquivos já desfeitos: estado limpo e novo teto de chamadas."""
        self._zerar(self.caderno.objetivo)
        self.caderno.erro = erro
        self.motor.orcamento.nova_abordagem()
        self.motor.por_papel.clear()

    def trabalhar(self, configuracao: str) -> str:
        return self.rodar(AGENTE)["resumo"] if configuracao == "A" else self.configuracao_b()

    def corrigir(self, configuracao: str, erro: str) -> str:
        self.caderno.erro = erro
        return self.rodar(AGENTE if configuracao == "A" else EDITOR)["resumo"]

    def pendencias(self) -> str:
        """Usos de nomes removidos que sobraram no projeto, um por linha."""
        return "\n".join(orfas.usos(self.ctx, self.caderno.removidos, self.caderno.novos))

    def _ferramentas(self, chamadas: list[dict[str, Any]]) -> str:
        try:
            if any(c["ferramenta"] in MUDAM_O_PROJETO for c in chamadas):
                with self.motor.orcamento.pausa():
                    self.verificador.linha_de_base()  # só mede antes da primeira vez
                    self.restaurador.marcar()  # depois da base: o que os testes criam fica
            efeitos = acoes.aplicar(
                self.ctx, self.caderno, self.repeticao, chamadas, self.restaurador.guardar
            )
        except ErroRestauracao as erro:  # sem ponto de restauração, nada muda
            raise Encerrar("sem_restauracao", str(erro)) from erro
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
            if tipo in ("plano", "achados", "concluir"):
                return acao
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
    restaurador: Restaurador | None = None,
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
    confirmar, responder = ctx.permissoes.confirmar, ctx.responder
    ctx.permissoes.confirmar = orcamento.pausando(confirmar)
    ctx.responder = orcamento.pausando(responder)
    verificador = verificador or VerificadorProjeto(cfg, ctx)
    restaurador = restaurador or criar(cfg, ctx, pedido)
    tarefa = Tarefa(motor, ctx, pedido, verificador, restaurador)
    ponto = ""
    try:  # Ctrl+C atravessa, mas as perguntas e o caderno ficam em ordem
        with orcamento.pausa():
            verificador.iniciar()
        try:
            estado, texto = correcao.concluir(tarefa, configuracao, verificador, restaurador)
        except Encerrar as fim:
            estado, texto = fim.estado, texto_da_parada(fim)
            mudados = verificador.alterados(tarefa.caderno.arquivos)
            if mudados:
                texto += "\n" + t("tarefa.nao_verificado", arquivos=", ".join(mudados))
            usos = tarefa.pendencias()
            if usos:
                texto += "\n" + t("tarefa.orfas", usos=usos)
        arquivos = verificador.alterados(tarefa.caderno.arquivos)
    finally:
        ctx.permissoes.confirmar, ctx.responder = confirmar, responder
        tarefa.caderno.gravar(ctx.projeto)
        try:  # também no Ctrl+C: o que ficou mudado continua podendo ser desfeito
            ponto = restaurador.selar()
        except ErroRestauracao as erro:
            ctx.emissor.emitir(
                "erro", codigo="restauracao", mensagem="desfazer.nao_selou", detalhes=str(erro)
            )
    return publicar(
        ctx.emissor,
        orcamento,
        estado=estado,
        texto=texto,
        modo=modo.nome,
        arquivos=arquivos,
        trilha=motor.trilha,
        ponto=ponto,
    )
