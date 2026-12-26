"""3 tentativas, desfazer, segunda abordagem e a pergunta final."""

from dataclasses import replace

import pytest
from test_orquestrador import TROCA, Roteiro, concluir, usar

from jasmim.config import carregar_config
from jasmim.ferramentas import criar_contexto
from jasmim.nucleo.orquestrador import executar_tarefa
from jasmim.nucleo.verificador import Verificacao
from jasmim.restauracao import listar_pontos


class Verificador:
    """Reprova enquanto o arquivo não tiver o texto esperado."""

    def __init__(self, esperado="a + b"):
        self.esperado = esperado
        self.vezes = 0

    def verificar(self, ctx, mudancas):
        self.vezes += 1
        ok = self.esperado in (ctx.projeto / "a.py").read_text(encoding="utf-8")
        return Verificacao(ok, "" if ok else "FAILED test_somar", "" if ok else "testes")


ERRADA = ("substituir_trecho", {"caminho": "a.py", "antigo": "a - b", "novo": "a * b"})
CONSERTO = ("substituir_trecho", {"caminho": "a.py", "antigo": "a * b", "novo": "a + b"})


@pytest.fixture
def cfg(dados_tmp):
    return carregar_config()


@pytest.fixture
def ctx(cfg, projeto, escrever):
    escrever("a.py", "def somar(a, b):\n    return a - b\n")
    return criar_contexto(cfg, projeto, confirmar=lambda _: "sim")


def conteudo(projeto):
    return (projeto / "a.py").read_text(encoding="utf-8")


def test_a_falha_volta_ao_modelo_e_ele_conserta(cfg, ctx, projeto):
    modelo = Roteiro(usar(ERRADA), concluir(), usar(CONSERTO), concluir())
    verificador = Verificador()
    r = executar_tarefa(modelo, cfg, ctx, "some", verificador=verificador)
    assert (r.estado, r.chamadas, verificador.vezes) == ("concluida", 4, 2)
    assert "FAILED test_somar" in modelo.pedidos[2]["mensagens"][1]["content"]
    assert r.ponto == listar_pontos(projeto, cfg.dados.raiz)[0].id


def test_sem_mudanca_entre_tentativas_nao_verifica_de_novo(cfg, ctx):
    modelo = Roteiro(usar(ERRADA), *[concluir()] * 3, *[concluir()])
    verificador = Verificador()
    executar_tarefa(modelo, cfg, ctx, "some", verificador=verificador)
    assert verificador.vezes == 1


def test_segunda_abordagem_comeca_do_zero_e_com_a_busca_ampliada(cfg, ctx, projeto):
    modelo = Roteiro(usar(ERRADA), *[concluir()] * 3, usar(TROCA), concluir("Agora foi."))
    r = executar_tarefa(modelo, cfg, ctx, "some", verificador=Verificador())
    assert (r.estado, r.texto) == ("concluida", "Agora foi.")
    segunda = modelo.pedidos[4]["mensagens"][1]["content"]
    assert "foi desfeita" in segunda and "FAILED test_somar" in segunda
    assert "return a + b" in conteudo(projeto)


def test_segunda_abordagem_que_nao_muda_nada_nao_e_sucesso(cfg, ctx, projeto):
    modelo = Roteiro(usar(ERRADA), *[concluir()] * 3, concluir("Pronto!"))
    r = executar_tarefa(modelo, cfg, ctx, "some", verificador=Verificador())
    assert r.estado == "verificacao_falhou" and r.arquivos == []
    assert "return a - b" in conteudo(projeto) and r.ponto is None


def test_limite_de_chamadas_vale_por_abordagem(cfg, ctx, projeto, escrever):
    cfg = replace(cfg, tarefa=replace(cfg.tarefa, max_chamadas=2))
    modelo = Roteiro(usar(ERRADA), concluir(), usar(TROCA), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "some", verificador=Verificador())
    assert (r.estado, r.chamadas) == ("concluida", 4)


@pytest.mark.parametrize(
    "escolha, esperado", [("Desfazer tudo", "a - b"), ("Manter as alterações", "a * b")]
)
def test_depois_de_duas_abordagens_pergunta(cfg, ctx, projeto, escolha, esperado):
    respostas = iter(["Ver detalhes", escolha])
    ctx.responder = lambda _: next(respostas)
    uma = [usar(ERRADA), *[concluir()] * 3]
    r = executar_tarefa(Roteiro(*uma, *uma), cfg, ctx, "some", verificador=Verificador())
    assert r.estado == "verificacao_falhou" and "testes" in r.texto.lower()
    assert esperado in conteudo(projeto)


def test_sem_quem_responda_mantem_e_explica(cfg, ctx, projeto):
    uma = [usar(ERRADA), *[concluir()] * 3]
    r = executar_tarefa(Roteiro(*uma, *uma), cfg, ctx, "some", verificador=Verificador())
    assert r.estado == "verificacao_falhou" and "FAILED test_somar" in r.texto
    assert "a * b" in conteudo(projeto) and r.ponto
