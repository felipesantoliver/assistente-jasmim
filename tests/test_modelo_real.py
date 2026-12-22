"""Teste com o modelo de verdade: o JSON com esquema sempre vem válido?

Só roda com JASMIM_TESTE_REAL=1 e usa o llama-server e o modelo registrados
(`jasmim servidor instalar` e `jasmim modelo baixar`), com o contexto e as camadas da última
calibração. Rode com:  pytest -s -q tests\\test_modelo_real.py  (o -s mostra a tabela).
Opcional: JASMIM_TESTE_PENSAR=1 testa também o JSON com o raciocínio ligado (lento).
"""

import os
import time
from pathlib import Path

import pytest

from jasmim.config import carregar_config
from jasmim.dados import ler_estado
from jasmim.nucleo.cliente import ClienteLlama, ErroCliente
from jasmim.servidor import binario
from jasmim.servidor.calibracao import ler_calibracao
from jasmim.servidor.gerenciador import ServidorLlama

pytestmark = [
    pytest.mark.real,
    pytest.mark.skipif(
        os.environ.get("JASMIM_TESTE_REAL") != "1", reason="defina JASMIM_TESTE_REAL=1"
    ),
]

_CHAMADA = {
    "type": "object",
    "required": ["ferramenta", "args"],
    "properties": {
        "ferramenta": {"enum": ["ver", "buscar", "executar", "criar_arquivo", "substituir_trecho"]},
        "args": {"type": "object"},
    },
    "additionalProperties": False,
}
ESQUEMA = {
    "oneOf": [
        {
            "type": "object",
            "required": ["acao", "chamadas"],
            "properties": {
                "acao": {"const": "usar_ferramentas"},
                "chamadas": {"type": "array", "items": _CHAMADA, "minItems": 1, "maxItems": 3},
            },
            "additionalProperties": False,
        },
        {
            "type": "object",
            "required": ["acao", "resumo"],
            "properties": {"acao": {"const": "concluir"}, "resumo": {"type": "string"}},
            "additionalProperties": False,
        },
        {
            "type": "object",
            "required": ["acao", "pergunta", "opcoes"],
            "properties": {
                "acao": {"const": "perguntar"},
                "pergunta": {"type": "string"},
                "opcoes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 2,
                    "maxItems": 4,
                },
            },
            "additionalProperties": False,
        },
    ]
}
SISTEMA = (
    "Você é um assistente de programação. Responda só com JSON no formato pedido. "
    "Ferramentas: ver, buscar, executar, criar_arquivo, substituir_trecho."
)
PEDIDOS = [
    "Preciso ver o conteúdo do arquivo main.py.",
    "Procure onde a função calcular_total é usada.",
    "Liste o que há na pasta src.",
    "Rode os testes do projeto.",
    "Crie um arquivo notas.txt com a palavra olá.",
    "Troque tempo por timeout_s na função executar_tarefa.",
    "Terminei tudo, pode encerrar.",
    "Não sei qual arquivo editar; pergunte ao usuário.",
    "Arrume o sistema.",
    "Qual modelo você é?",
]


@pytest.fixture(scope="module")
def ambiente():
    cfg = carregar_config()
    modelo = ler_estado(cfg.dados).get("modelo_arquivo")
    if not modelo or not Path(modelo).is_file():
        pytest.skip("nenhum modelo registrado (jasmim modelo baixar)")
    if cfg.servidor.comando:
        comando, cwd = list(cfg.servidor.comando), None
    else:
        exe = binario.localizar(cfg.dados, cfg.servidor.llama_cpp_tag, cfg.servidor.backend)
        if exe is None:
            pytest.skip("llama-server não instalado (jasmim servidor instalar)")
        comando, cwd = [str(exe)], exe.parent
    calibracao = ler_calibracao(cfg.dados)
    ctx, ngl = (
        (calibracao["ctx"], calibracao["ngl"]) if calibracao else cfg.calibracao.candidatos[0]
    )
    servidor = ServidorLlama(
        comando_base=comando,
        modelo=Path(modelo),
        ctx=ctx,
        ngl=ngl,
        log_path=cfg.dados.logs / "llama-server-teste-real.log",
        host=cfg.servidor.host,
        porta=0,
        extras=cfg.servidor.extras,
        timeout_inicio_s=cfg.servidor.inicio_timeout_s,
        cwd=cwd,
    )
    servidor.iniciar()
    print(f"\nmodelo: {Path(modelo).name} | contexto {ctx} | camadas na GPU {ngl}")
    yield servidor, cfg
    servidor.parar()


def _rodar(cliente, pedidos, *, pensar=False, max_tokens=300):
    linhas = []
    for pedido in pedidos:
        inicio = time.monotonic()
        try:
            r = cliente.completar(
                [{"role": "system", "content": SISTEMA}, {"role": "user", "content": pedido}],
                esquema=ESQUEMA,
                nome_esquema="acao",
                max_tokens=max_tokens,
                pensar=pensar,
            )
            resultado, acao = "ok", r.dados["acao"]
            tok_s = r.timings.predicted_per_second
        except ErroCliente as erro:
            resultado, acao, tok_s = erro.codigo, "-", 0.0
        linhas.append((pedido[:38], resultado, acao, time.monotonic() - inicio, tok_s))
    return linhas


def _mostrar(titulo, linhas):
    print(f"\n== {titulo} ==")
    for pedido, resultado, acao, segundos, tok_s in linhas:
        print(f"{resultado:<16} {acao:<17} {segundos:6.1f}s {tok_s:5.1f} tok/s  {pedido}")
    validos = sum(1 for linha in linhas if linha[1] == "ok")
    print(f"válidos: {validos}/{len(linhas)}")
    return validos


def test_esquema_formato_openai_sempre_valido(ambiente):
    servidor, cfg = ambiente
    cliente = ClienteLlama(servidor.url_base, timeout_s=cfg.cliente.timeout_s)
    linhas = _rodar(cliente, PEDIDOS)
    validos = _mostrar("json_schema, formato openai (o padrão do app)", linhas)
    assert validos == len(PEDIDOS)


def test_esquema_formato_plano_informativo(ambiente):
    servidor, cfg = ambiente
    cliente = ClienteLlama(
        servidor.url_base, timeout_s=cfg.cliente.timeout_s, formato_esquema="plano"
    )
    _mostrar("json_schema, formato plano (alternativa)", _rodar(cliente, PEDIDOS[:4]))


@pytest.mark.skipif(
    os.environ.get("JASMIM_TESTE_PENSAR") != "1", reason="defina JASMIM_TESTE_PENSAR=1 (lento)"
)
def test_esquema_com_raciocinio_ligado_informativo(ambiente):
    servidor, cfg = ambiente
    cliente = ClienteLlama(servidor.url_base, timeout_s=cfg.cliente.timeout_s)
    _mostrar(
        "json_schema com raciocínio LIGADO",
        _rodar(cliente, PEDIDOS[:2], pensar=True, max_tokens=2000),
    )
