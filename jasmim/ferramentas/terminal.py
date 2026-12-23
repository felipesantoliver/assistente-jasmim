"""Respostas pelo terminal (CLI): perguntas e confirmações lidas do stdin."""

from __future__ import annotations

from typing import Any

from jasmim.i18n import t


def responder(pergunta: dict[str, Any]) -> str:
    print(pergunta["pergunta"])
    for numero, opcao in enumerate(pergunta["opcoes"], 1):
        print(f"  {numero}. {opcao}")
    try:
        resposta = input(t("term.sua_resposta") + " ").strip()
    except EOFError:
        return ""
    if resposta.isdigit() and 1 <= int(resposta) <= len(pergunta["opcoes"]):
        return pergunta["opcoes"][int(resposta) - 1]
    return resposta


def confirmar(pedido: dict[str, Any]) -> str:
    print(t("term.confirmar", acao=pedido["acao"]))
    print(pedido["descricao"])
    try:
        resposta = input(t("term.sim_nao") + " ").strip().lower()
    except EOFError:
        return "nao"
    return "sim" if resposta in ("s", "sim", "y", "yes") else "nao"
