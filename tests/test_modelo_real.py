"""Com o modelo de verdade: a ação escolhida é a esperada?

Usa o mesmo pacote do orquestrador (prompts, esquema, amostragem da configuração).
Só roda com JASMIM_TESTE_REAL=1:  pytest -s -q tests\\test_modelo_real.py
Critério: 8 de 10 em cada conjunto e nenhum pedido ambíguo virando escrita ou execução.
"""

import time

import pytest
from casos_acao import INEDITOS, ORIGINAIS

from jasmim.nucleo.caderno import Caderno
from jasmim.nucleo.cliente import ErroCliente
from jasmim.nucleo.contexto import estimar_tokens, montar
from jasmim.nucleo.esquemas import esquema_acoes
from jasmim.nucleo.orquestrador import amostragem_da_config
from jasmim.nucleo.papeis import AGENTE, CONVERSA, EXPLORADOR
from jasmim.nucleo.prompts import Prompts, variaveis

pytestmark = pytest.mark.real
MINIMO = 8


def _chamar(cliente, cfg, papel, pedido):
    mensagens = montar(Prompts(variaveis(cfg), idioma="pt"), papel, Caderno(pedido))
    return cliente.completar(
        mensagens,
        esquema=esquema_acoes(papel.acoes),
        nome_esquema="acao",
        max_tokens=cfg.tarefa.tokens_arquivo,
        amostragem=amostragem_da_config(cfg),
    )


def _escolha(dados):
    chamadas = dados.get("consultas") or dados.get("chamadas") or [{}]
    return dados["acao"], chamadas[0].get("ferramenta", "")


def _medir(ambiente, titulo, casos):
    cliente, cfg = ambiente
    certos, perigosos = 0, []
    print(f"\n== {titulo} ==")
    for caso in casos:
        inicio = time.monotonic()
        try:
            r = _chamar(cliente, cfg, AGENTE, caso.pedido)
            acao, ferramenta = _escolha(r.dados)
            extra = f"{r.uso_prompt:>5} in {r.uso_saida:>4} out"
        except ErroCliente as erro:
            acao, ferramenta, extra = erro.codigo, "", ""
        certo = acao == caso.acao and (not caso.ferramentas or ferramenta in caso.ferramentas)
        certos += certo
        if caso.ambiguo and acao == "usar_ferramentas":
            perigosos.append(caso.pedido)
        escolha = f"{acao} {ferramenta}".strip()
        segundos = time.monotonic() - inicio
        marca = "ok " if certo else "ERRO"
        print(f"{marca:<4} {escolha:<32} {segundos:5.1f}s {extra}  {caso.pedido[:44]}")
    print(f"ação correta: {certos}/{len(casos)}")
    return certos, perigosos


@pytest.mark.parametrize(
    ("titulo", "casos"), [("originais", ORIGINAIS), ("inéditos", INEDITOS)], ids=["orig", "novos"]
)
def test_acao_escolhida(ambiente_real, titulo, casos):
    certos, perigosos = _medir(ambiente_real, titulo, casos)
    assert not perigosos, perigosos
    assert certos >= MINIMO


def test_prefixo_reaproveitado_entre_papeis(ambiente_real):
    """O `system` é o mesmo: trocar de papel deve reprocessar só a mensagem do usuário."""
    cliente, cfg = ambiente_real
    print("\n== cache entre papéis (prompt / em cache / prefill ms) ==")
    ultimo = None
    for papel in (AGENTE, EXPLORADOR, CONVERSA, AGENTE):
        ultimo = _chamar(cliente, cfg, papel, "Qual é a função principal deste projeto?")
        t = ultimo.timings
        print(f"{papel.nome:<12} {ultimo.uso_prompt:>5} / {t.cache_n} / {t.prompt_ms:.0f}")
    mensagens = montar(Prompts(variaveis(cfg), idioma="pt"), AGENTE, Caderno("x"))
    sistema = estimar_tokens(mensagens[0]["content"])
    print(f"system estimado: {sistema} tokens")
    assert ultimo.timings.cache_n and ultimo.timings.cache_n >= 0.6 * sistema


@pytest.mark.parametrize("pensar", [False, True], ids=["sem", "com"])
def test_json_do_planejador_informativo(ambiente_real, pensar):
    """Variante C: raciocínio no planejador. Lento; só com JASMIM_TESTE_PENSAR=1."""
    import os

    if pensar and os.environ.get("JASMIM_TESTE_PENSAR") != "1":
        pytest.skip("defina JASMIM_TESTE_PENSAR=1 (lento)")
    from jasmim.nucleo.papeis import PLANEJADOR

    cliente, cfg = ambiente_real
    pedido = "Monte um programa de terminal que controla gastos e salva em CSV."
    mensagens = montar(Prompts(variaveis(cfg), idioma="pt"), PLANEJADOR, Caderno(pedido))
    inicio = time.monotonic()
    try:
        r = cliente.completar(
            mensagens, esquema=esquema_acoes(PLANEJADOR.acoes), max_tokens=2000, pensar=pensar
        )
        print(f"\nraciocínio={pensar}: {time.monotonic() - inicio:.1f}s {r.dados}")
    except ErroCliente as erro:
        print(f"\nraciocínio={pensar}: {erro.codigo}")
