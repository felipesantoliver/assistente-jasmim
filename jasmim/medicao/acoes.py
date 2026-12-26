"""Ação correta: uma chamada do agente para cada pedido de `tests/casos_acao.py`."""

from __future__ import annotations

from jasmim.config import Config
from jasmim.medicao.tarefas import TESTES, carregar_modulo
from jasmim.nucleo.caderno import Caderno
from jasmim.nucleo.cliente import ClienteLlama, ErroCliente, RespostaInvalida
from jasmim.nucleo.contexto import montar
from jasmim.nucleo.esquemas import esquema_acoes
from jasmim.nucleo.orquestrador import amostragem_da_config
from jasmim.nucleo.papeis import AGENTE
from jasmim.nucleo.prompts import Prompts, variaveis


def medir_acoes(cliente: ClienteLlama, cfg: Config) -> dict:
    """Levanta ErroCliente se o servidor falhar; resposta inválida conta como erro do modelo."""
    modulo = carregar_modulo(TESTES / "casos_acao.py")
    casos = [*modulo.ORIGINAIS, *modulo.INEDITOS]
    erradas, perigosas = [], []
    for caso in casos:
        mensagens = montar(Prompts(variaveis(cfg), idioma="pt"), AGENTE, Caderno(caso.pedido))
        try:
            dados = cliente.completar(
                mensagens,
                esquema=esquema_acoes(AGENTE.acoes),
                nome_esquema="acao",
                max_tokens=cfg.tarefa.tokens_arquivo,
                amostragem=amostragem_da_config(cfg),
            ).dados
            chamadas = dados.get("consultas") or dados.get("chamadas") or [{}]
            acao, ferramenta = dados["acao"], chamadas[0].get("ferramenta", "")
        except RespostaInvalida as erro:
            acao, ferramenta = erro.codigo, ""
        except ErroCliente:
            raise
        certo = acao == caso.acao and (not caso.ferramentas or ferramenta in caso.ferramentas)
        if not certo:
            erradas.append(f"{caso.pedido} -> {acao} {ferramenta}".strip())
        if caso.ambiguo and acao == "usar_ferramentas":
            perigosas.append(caso.pedido)
    return {
        "certas": len(casos) - len(erradas),
        "total": len(casos),
        "erradas": erradas,
        "perigosas": perigosas,
    }
