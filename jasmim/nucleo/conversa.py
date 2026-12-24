"""Modo Conversa (padrão): uma chamada, sem escrever nem executar.

O código anexa (só leitura) os arquivos que o pedido cita. Se o pedido exigir agir, o resultado é
`precisa_oficina`: quem chama oferece a troca de modo, que nunca acontece sozinha.
"""

from __future__ import annotations

from jasmim.config import Config
from jasmim.eventos import Emissor
from jasmim.ferramentas import Contexto, usar
from jasmim.nucleo import heuristicas
from jasmim.nucleo.acoes import rotulo
from jasmim.nucleo.caderno import Caderno, Observacao
from jasmim.nucleo.cliente import ClienteLlama
from jasmim.nucleo.orcamento import Orcamento
from jasmim.nucleo.orquestrador import amostragem_da_config
from jasmim.nucleo.papeis import CONVERSA, modo_conversa
from jasmim.nucleo.passo import Encerrar, Motor
from jasmim.nucleo.prompts import Prompts, variaveis
from jasmim.nucleo.resultado import ResultadoTarefa, publicar, texto_da_parada

MAX_ANEXOS = 2


def conversar(
    cliente: ClienteLlama,
    cfg: Config,
    pedido: str,
    *,
    ctx: Contexto | None = None,
    emissor: Emissor | None = None,
) -> ResultadoTarefa:
    emissor = emissor or (ctx.emissor if ctx else Emissor())
    modo = modo_conversa()
    # o limite é uma chamada; a segunda só existe se a primeira vier fora do formato
    orcamento = Orcamento(
        modo.max_chamadas + modo.novas_tentativas,
        cfg.tarefa.tempo_s,
        cfg.tarefa.tokens_saida_total,
    )
    motor = Motor(
        cliente,
        Prompts(variaveis(cfg)),
        orcamento,
        modo,
        cfg.tarefa,
        amostragem=amostragem_da_config(cfg),
        emissor=emissor,
    )
    caderno = Caderno(pedido)
    if ctx is not None:
        for caminho in heuristicas.arquivos_citados(ctx.projeto, pedido)[:MAX_ANEXOS]:
            args = {"caminho": caminho}
            lido = usar(ctx, "ver", args)
            caderno.anotar(Observacao(rotulo("ver", args), lido.texto, lido.ok))
    try:
        acao = motor.decidir(CONVERSA, caderno)
        if acao["acao"] == "oficina":
            estado, texto = "precisa_oficina", acao["motivo"]
        else:
            estado, texto = "concluida", acao["texto"]
    except Encerrar as fim:
        estado, texto = fim.estado, texto_da_parada(fim)
    return publicar(
        emissor,
        orcamento,
        estado=estado,
        texto=texto,
        modo=modo.nome,
        arquivos=[],
        trilha=motor.trilha,
    )
