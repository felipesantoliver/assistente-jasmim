"""Modo Oficina: o código decide a próxima chamada; o modelo só escolhe a ação.

A: um agente único. B: planejador ou explorador quando o código acha preciso, editor e, em
mudança grande, revisor. Laço: escolher ação, executar, observar, repetir até concluir ou
estourar o orçamento. Depois vêm a verificação e as novas tentativas (`ciclo.py`).
"""

from __future__ import annotations

from jasmim.config import Config
from jasmim.ferramentas import Contexto
from jasmim.i18n import t
from jasmim.nucleo.ciclo import Ciclo
from jasmim.nucleo.cliente import Amostragem, ClienteLlama
from jasmim.nucleo.orcamento import Orcamento
from jasmim.nucleo.papeis import CONFIGURACOES, modo_oficina
from jasmim.nucleo.passo import Motor
from jasmim.nucleo.prompts import Prompts, variaveis
from jasmim.nucleo.resultado import ResultadoTarefa, publicar
from jasmim.nucleo.tarefa import Tarefa
from jasmim.nucleo.verificador import Verificador, VerificadorNulo
from jasmim.restauracao import Restauracao


def amostragem_da_config(cfg: Config) -> Amostragem:
    a = cfg.amostragem
    return Amostragem(a.temperatura, a.top_p, a.top_k, a.presence_penalty)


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
    restauracao = Restauracao(ctx.projeto, cfg.dados.raiz, pedido)
    originais = ctx.permissoes.confirmar, ctx.responder, ctx.antes_de_alterar
    ctx.permissoes.confirmar = orcamento.pausando(originais[0])
    ctx.responder = orcamento.pausando(originais[1])
    ctx.antes_de_alterar = restauracao.antes_de_alterar
    ctx.criados.clear()
    try:
        ciclo = Ciclo(
            lambda: Tarefa(motor, ctx, pedido),
            configuracao,
            verificador or VerificadorNulo(),
            restauracao,
            cfg.tarefa,
        )
        r = ciclo.rodar()
        estado, texto, v = r.estado, r.texto, r.verificacao
        if estado == "verificacao_falhou":
            texto = f"{texto}\n{ciclo.explicar(r)}"
        elif v and not v.ok:  # parou por tempo, tokens ou pergunta, com o projeto reprovado
            texto = f"{texto}\n{v.resumo}"
        if v and v.notas:
            texto = f"{texto}\n{t('tarefa.notas_verificacao', notas='; '.join(v.notas))}"
        tarefa = ciclo.tarefa
        usos = "" if v and v.passo == "impacto" else tarefa.pendencias()
        if usos and restauracao.alterados():
            if estado == "concluida":
                estado = "verificacao_falhou"
            texto = f"{texto}\n{t('tarefa.orfas', usos=usos)}"
        # o resumo é do modelo: não deixa passar como feito um comando que não rodou
        if estado == "concluida" and tarefa.caderno.comando_falhou:
            texto = f"{texto}\n{t('tarefa.comando_falhou', comando=tarefa.caderno.comando_falhou)}"
        arquivos = restauracao.alterados()
        tarefa.caderno.gravar(ctx.projeto)
    finally:
        ctx.permissoes.confirmar, ctx.responder, ctx.antes_de_alterar = originais
        restauracao.fechar()
    return publicar(
        ctx.emissor,
        orcamento,
        estado=estado,
        texto=texto,
        modo=modo.nome,
        arquivos=arquivos,
        trilha=motor.trilha,
        ponto=restauracao.ponto.id if restauracao.ponto else None,
        repetidas=motor.repetidas,
    )
