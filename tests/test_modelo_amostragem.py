"""Temperatura 0 contra a amostragem recomendada pela Qwen para o modo sem raciocínio.

Só roda com JASMIM_TESTE_REAL=1:  pytest -s -q tests\\test_modelo_amostragem.py
JASMIM_AMOSTRAGEM_REPS muda as repetições das opções sorteadas (padrão 3).
Mede JSON válido, ação correta, chamada repetida (o resultado já está nas Observações) e cópia
exata do trecho `antigo` numa edição.
"""

import json
import os
import time

import pytest
from casos_acao import EDICOES, INEDITOS, ORIGINAIS

from jasmim.nucleo.acoes import rotulo
from jasmim.nucleo.caderno import Caderno, Observacao
from jasmim.nucleo.cliente import Amostragem, ErroCliente
from jasmim.nucleo.contexto import montar
from jasmim.nucleo.esquemas import esquema_acoes
from jasmim.nucleo.papeis import AGENTE
from jasmim.nucleo.prompts import Prompts, variaveis

pytestmark = pytest.mark.real

OPCOES = {
    "temperatura 0": Amostragem(0.0),
    "qwen": Amostragem(0.7, 0.8, 20, 1.5),
    "qwen sem penalidade": Amostragem(0.7, 0.8, 20, 0.0),
}
REPETICOES = [
    ("Mostre o que tem em main.py.", "main.py", "1| print('oi')"),
    ("Liste a pasta src.", "src", "src/a.py (10 B)\nsrc/b.py (20 B)"),
    ("Abra o arquivo dados.csv.", "dados.csv", "1| nome,idade\n2| Ana,30"),
    ("Veja o conteúdo de LICENSE.", "LICENSE", "1| MIT License"),
]


def _lido(pedido, caminho, texto):
    caderno = Caderno(pedido)
    args = {"caminho": caminho}
    caderno.anotar(Observacao(rotulo("ver", args), texto, True, "x"))
    return caderno


def _numerado(conteudo):
    return "\n".join(f"{n}| {x}" for n, x in enumerate(conteudo.rstrip("\n").split("\n"), 1))


def _uma(cliente, cfg, amostragem, caderno):
    try:
        r = cliente.completar(
            montar(Prompts(variaveis(cfg), idioma="pt"), AGENTE, caderno),
            esquema=esquema_acoes(AGENTE.acoes),
            max_tokens=cfg.tarefa.tokens_arquivo,
            amostragem=amostragem,
        )
    except ErroCliente:
        return None
    return r.dados


def _primeira(dados):
    chamadas = (dados or {}).get("consultas") or (dados or {}).get("chamadas") or [{}]
    return chamadas[0].get("ferramenta", ""), chamadas[0].get("args", {})


def _medir(cliente, cfg, amostragem, sementes):
    total = {"chamadas": 0, "validos": 0, "acao": 0, "casos": 0, "repetidas": 0, "copia": 0}
    inicio = time.monotonic()
    for semente in sementes:
        a = Amostragem(**{**amostragem.__dict__, "semente": semente})
        for caso in ORIGINAIS + INEDITOS:
            dados = _uma(cliente, cfg, a, Caderno(caso.pedido))
            ferramenta = _primeira(dados)[0]
            total["chamadas"] += 1
            total["casos"] += 1
            total["validos"] += dados is not None
            total["acao"] += (
                bool(dados)
                and dados["acao"] == caso.acao
                and (not caso.ferramentas or ferramenta in caso.ferramentas)
            )
        for pedido, caminho, texto in REPETICOES:
            dados = _uma(cliente, cfg, a, _lido(pedido, caminho, texto))
            ferramenta, args = _primeira(dados)
            total["chamadas"] += 1
            total["validos"] += dados is not None
            total["repetidas"] += ferramenta == "ver" and args.get("caminho") == caminho
        for edicao in EDICOES:
            caderno = _lido(edicao.pedido, edicao.arquivo, _numerado(edicao.conteudo))
            dados = _uma(cliente, cfg, a, caderno)
            ferramenta, args = _primeira(dados)
            total["chamadas"] += 1
            total["validos"] += dados is not None
            total["copia"] += (
                ferramenta == "substituir_trecho"
                and edicao.conteudo.count(args.get("antigo") or "\0") == 1
                and args.get("antigo") != args.get("novo")
            )
    total["segundos"] = round(time.monotonic() - inicio)
    return total


def test_comparar_amostragem(ambiente_real):
    cliente, cfg = ambiente_real
    reps = int(os.environ.get("JASMIM_AMOSTRAGEM_REPS", "3"))
    resultados = {}
    for nome, amostragem in OPCOES.items():
        sementes = [1] if amostragem.temperatura == 0 else list(range(1, reps + 1))
        r = resultados[nome] = _medir(cliente, cfg, amostragem, sementes)
        n = len(sementes)
        print(
            f"\n{nome:<22} JSON {r['validos']}/{r['chamadas']} | ação {r['acao']}/{r['casos']}"
            f" | repetiu {r['repetidas']}/{4 * n} | cópia exata {r['copia']}/{4 * n}"
            f" | {r['segundos']} s",
            flush=True,
        )
    destino = cfg.dados.raiz / "amostragem.json"
    destino.write_text(json.dumps(resultados, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nsalvo em {destino}")
