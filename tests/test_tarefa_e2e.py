"""`jasmim tarefa` e `jasmim conversa` de ponta a ponta contra o llama-server simulado."""

import json
import sys

import pytest
from conftest import FALSO
from fixtures.mini_projeto import criar

from jasmim import cli
from jasmim.dados import gravar_estado


@pytest.fixture
def pronto(dados_tmp, modelo_falso, tmp_path, monkeypatch):
    """Dados com modelo e servidor falsos, mini-projeto criado e "s" para toda confirmação."""
    dados_tmp.garantir()
    comando = json.dumps([sys.executable, str(FALSO)])
    dados_tmp.usuario_toml.write_text(f"[servidor]\ncomando = {comando}\n", encoding="utf-8")
    gravar_estado(dados_tmp, modelo_arquivo=str(modelo_falso))
    pasta = tmp_path / "mini"
    criar(pasta)
    monkeypatch.setattr("builtins.input", lambda _="": "s")

    def roteiro(*respostas):
        arquivo = tmp_path / "roteiro.json"
        arquivo.write_text(json.dumps(respostas), encoding="utf-8")
        monkeypatch.setenv("FALSO_ROTEIRO", str(arquivo))

    return pasta, roteiro


def _usar(ferramenta, **args):
    return {"acao": "usar_ferramentas", "chamadas": [{"ferramenta": ferramenta, "args": args}]}


def test_tarefa_corrige_o_bug(pronto, capsys):
    pasta, roteiro = pronto
    consulta = {"ferramenta": "ver", "args": {"caminho": "calc.py"}}
    roteiro(
        {"acao": "precisa", "consultas": [consulta]},
        _usar("substituir_trecho", caminho="calc.py", antigo="n - 1]", novo="n]"),
        _usar("executar", comando=["python", "-c", "print('rodou')"]),
        {"acao": "concluir", "resumo": "Corrigi o limite da soma."},
    )
    assert cli.main(["tarefa", "a soma pula um item", "--pasta", str(pasta)]) == 0
    saida = capsys.readouterr().out
    assert "valores[: n])" in (pasta / "calc.py").read_text(encoding="utf-8")
    assert "Corrigi o limite" in saida and "rodou" in saida
    assert "chamadas: 4" in saida


def test_conversa_oferece_a_oficina_e_so_muda_com_sim(pronto, monkeypatch, capsys):
    pasta, roteiro = pronto
    roteiro(
        {"acao": "oficina", "motivo": "precisa editar o calc.py"},
        {"acao": "concluir", "resumo": "Abri a Oficina."},
    )
    args = ["conversa", "conserte o calc.py", "--pasta", str(pasta)]
    monkeypatch.setattr("builtins.input", lambda _="": "n")
    assert cli.main(args) == 0
    assert "Abri a Oficina." not in capsys.readouterr().out
    monkeypatch.setattr("builtins.input", lambda _="": "s")
    assert cli.main(args) == 0
    assert "Abri a Oficina." in capsys.readouterr().out


def test_pasta_inexistente(pronto, capsys):
    assert cli.main(["tarefa", "x", "--pasta", "nao-existe"]) == 1
    assert "nao-existe" in capsys.readouterr().err
