"""O laço da Oficina e o modo Conversa com um modelo de roteiro (as ferramentas são as reais)."""

import json
from dataclasses import replace

import pytest

from jasmim.config import carregar_config
from jasmim.eventos import Emissor
from jasmim.ferramentas import criar_contexto
from jasmim.i18n import pt
from jasmim.nucleo.cliente import ClienteLlama, ErroCliente, Resposta, RespostaInvalida, Timings
from jasmim.nucleo.conversa import conversar
from jasmim.nucleo.orquestrador import executar_tarefa
from jasmim.nucleo.verificador import Verificacao


class Roteiro:
    """Devolve as respostas em ordem, conferindo cada uma contra o esquema pedido."""

    timeout_s = 30.0

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos = []

    def completar(self, mensagens, *, esquema, max_tokens, **_):
        self.pedidos.append({"mensagens": mensagens, "esquema": esquema, "teto": max_tokens})
        item = self.respostas.pop(0)
        if isinstance(item, Exception):
            raise item
        ClienteLlama._validar(json.dumps(item), "stop", esquema)
        return Resposta("", item, "", Timings(), 100, 20)

    def acoes(self, n):
        return [o["properties"]["acao"]["const"] for o in self.pedidos[n]["esquema"]["oneOf"]]


def precisa(caminho):
    return {"acao": "precisa", "consultas": [{"ferramenta": "ver", "args": {"caminho": caminho}}]}


def usar(*chamadas):
    itens = [{"ferramenta": f, "args": a} for f, a in chamadas]
    return {"acao": "usar_ferramentas", "chamadas": itens}


def concluir(texto="Feito."):
    return {"acao": "concluir", "resumo": texto}


TROCA = ("substituir_trecho", {"caminho": "a.py", "antigo": "a - b", "novo": "a + b"})


@pytest.fixture
def cfg(dados_tmp):
    return carregar_config()


@pytest.fixture
def ctx(cfg, projeto, escrever):
    escrever("a.py", "def somar(a, b):\n    return a - b\n")
    emissor = Emissor()
    contexto = criar_contexto(cfg, projeto, emissor=emissor, confirmar=lambda _: "sim")
    contexto.eventos = []
    emissor.assinar(contexto.eventos.append)
    return contexto


def test_modo_a_le_edita_e_conclui(cfg, ctx, projeto):
    modelo = Roteiro(precisa("a.py"), usar(TROCA), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "a soma está errada")
    assert (r.estado, r.modo, r.chamadas) == ("concluida", "oficina", 3)
    assert r.arquivos == ["a.py"] and (r.tokens_entrada, r.tokens_saida) == (300, 60)
    assert "a + b" in (projeto / "a.py").read_text(encoding="utf-8")
    assert "return a - b" in modelo.pedidos[1]["mensagens"][1]["content"]  # viu o arquivo
    assert len({p["mensagens"][0]["content"] for p in modelo.pedidos}) == 1
    assert (projeto / ".agente" / "caderno.md").is_file()
    assert ctx.eventos[-1].tipo == "tarefa_concluida"


def test_callbacks_voltam_ao_normal(cfg, ctx):
    original = ctx.permissoes.confirmar
    executar_tarefa(Roteiro(concluir()), cfg, ctx, "oi")
    assert ctx.permissoes.confirmar is original


def test_recusa_do_usuario_nao_altera_o_arquivo(cfg, ctx, projeto):
    ctx.permissoes.confirmar = lambda _: "nao"
    r = executar_tarefa(Roteiro(usar(TROCA), concluir("Não alterei.")), cfg, ctx, "troque")
    assert r.arquivos == [] and "a - b" in (projeto / "a.py").read_text(encoding="utf-8")


def test_falha_de_uma_acao_pula_as_seguintes(cfg, ctx, projeto):
    errada = ("substituir_trecho", {"caminho": "a.py", "antigo": "nao existe", "novo": "x"})
    modelo = Roteiro(usar(errada, TROCA), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "troque")
    assert r.arquivos == [] and "Não executada" in modelo.pedidos[1]["mensagens"][1]["content"]


def test_chamada_repetida_avisa_e_depois_para(cfg, ctx):
    modelo = Roteiro(precisa("a.py"), precisa("a.py"), precisa("a.py"), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "veja")
    assert (r.estado, r.chamadas) == ("repetida", 3)
    assert "já foi feita" in modelo.pedidos[2]["mensagens"][1]["content"]


def test_reler_depois_de_gravar_nao_e_repeticao(cfg, ctx):
    modelo = Roteiro(precisa("a.py"), usar(TROCA), precisa("a.py"), concluir())
    assert executar_tarefa(modelo, cfg, ctx, "troque e confira").estado == "concluida"


def test_resposta_invalida_tem_uma_nova_tentativa(cfg, ctx):
    ruim = RespostaInvalida("formato")
    modelo = Roteiro(ruim, concluir())
    r = executar_tarefa(modelo, cfg, ctx, "oi")
    assert (r.estado, r.chamadas) == ("concluida", 2)
    assert "fora do formato" in modelo.pedidos[1]["mensagens"][1]["content"]
    r = executar_tarefa(Roteiro(ruim, ruim), cfg, ctx, "oi")
    assert r.estado == "resposta_invalida"


def test_falha_do_servidor_encerra(cfg, ctx):
    r = executar_tarefa(Roteiro(ErroCliente("conexao", "caiu")), cfg, ctx, "oi")
    assert r.estado == "erro_modelo" and "caiu" in r.texto


def test_orcamento_de_chamadas_e_de_tokens(cfg, ctx, escrever):
    for n in range(8):
        escrever(f"b{n}.py")
    modelo = Roteiro(*[precisa(f"b{n}.py") for n in range(8)], concluir())
    r = executar_tarefa(modelo, cfg, ctx, "leia tudo")
    assert (r.estado, r.chamadas) == ("orcamento_chamadas", 8)
    curto = replace(cfg, tarefa=replace(cfg.tarefa, tokens_saida_total=40))
    r = executar_tarefa(Roteiro(precisa("a.py"), concluir()), curto, ctx, "veja")
    assert r.estado == "orcamento_tokens"


def test_pergunta_com_e_sem_quem_responda(cfg, ctx):
    pergunta = {"acao": "perguntar", "pergunta": "Qual?", "opcoes": ["um", "dois"]}
    r = executar_tarefa(Roteiro(pergunta), cfg, ctx, "arrume")
    assert r.estado == "pergunta" and "- dois" in r.texto
    ctx.responder = lambda _: "dois"
    modelo = Roteiro(pergunta, concluir())
    assert executar_tarefa(modelo, cfg, ctx, "arrume").estado == "concluida"
    assert "dois" in modelo.pedidos[1]["mensagens"][1]["content"]


def test_modo_b_explora_quando_o_alvo_nao_esta_claro(cfg, ctx):
    achados = {"acao": "achados", "resumo": "O erro está em a.py, linha 2."}
    modelo = Roteiro(achados, usar(TROCA), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "o total sai errado", configuracao="B")
    assert [p for p, _ in r.trilha] == ["explorador", "editor", "editor"]
    assert "usar_ferramentas" not in modelo.acoes(0)
    assert "linha 2" in modelo.pedidos[1]["mensagens"][1]["content"]


def test_modo_b_planeja_e_revisa_mudanca_grande(cfg, ctx):
    arquivos = [("criar_arquivo", {"caminho": f"m{n}.py", "conteudo": "x = 1\n"}) for n in "123"]
    plano = {"acao": "plano", "passos": ["criar os módulos"]}
    modelo = Roteiro(plano, usar(*arquivos), concluir("Criei."), concluir("Revisado."))
    r = executar_tarefa(modelo, cfg, ctx, "crie um programa de estoque", configuracao="B")
    assert [p for p, _ in r.trilha] == ["planejador", "editor", "editor", "revisor"]
    assert r.texto == "Revisado." and modelo.acoes(3)[-1] == "concluir"
    assert "1. criar os módulos" in modelo.pedidos[1]["mensagens"][1]["content"]
    assert modelo.pedidos[0]["teto"] == 512 and modelo.pedidos[1]["teto"] == 2048


def test_verificador_reprovado_muda_o_estado(cfg, ctx):
    class Reprova:
        def verificar(self, ctx, arquivos):
            return Verificacao(False, "teste falhou")

    # 3 verificações por abordagem; na 2ª abordagem o arquivo volta a ser como era
    modelo = Roteiro(usar(TROCA), concluir(), concluir(), concluir(), concluir("Desisto."))
    r = executar_tarefa(modelo, cfg, ctx, "troque", verificador=Reprova())
    assert (r.estado, r.chamadas) == ("verificacao_falhou", 5) and r.arquivos == []
    cfg = replace(cfg, tarefa=replace(cfg.tarefa, max_abordagens=1))
    modelo = Roteiro(usar(TROCA), concluir(), concluir(), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "troque", verificador=Reprova())
    assert r.estado == "verificacao_falhou" and "teste falhou" in r.texto


def test_conversa_anexa_o_arquivo_citado_e_nao_escreve(cfg, ctx, projeto):
    modelo = Roteiro({"acao": "responder", "texto": "Ela subtrai."})
    r = conversar(modelo, cfg, "o que faz o a.py?", ctx=ctx)
    assert (r.estado, r.modo, r.chamadas, r.texto) == ("concluida", "conversa", 1, "Ela subtrai.")
    assert "return a - b" in modelo.pedidos[0]["mensagens"][1]["content"]
    assert modelo.acoes(0) == ["responder", "oficina"]


def test_conversa_pede_a_oficina_sem_mudar_de_modo(cfg, ctx, projeto):
    antes = (projeto / "a.py").read_bytes()
    modelo = Roteiro({"acao": "oficina", "motivo": "precisa editar"})
    r = conversar(modelo, cfg, "corrija o a.py", ctx=ctx)
    assert r.estado == "precisa_oficina" and r.chamadas == 1
    assert (projeto / "a.py").read_bytes() == antes


def test_conversa_recusa_acao_fora_do_modo(cfg, ctx):
    r = conversar(Roteiro(usar(TROCA), usar(TROCA)), cfg, "troque", ctx=ctx)
    assert r.estado == "resposta_invalida" and r.arquivos == []


def test_toda_parada_tem_texto():
    estados = ["orcamento_chamadas", "orcamento_tempo", "orcamento_tokens", "repetida"]
    estados += ["resposta_invalida", "erro_modelo", "sem_resposta", "pergunta"]
    assert all(f"tarefa.estado.{e}" in pt.TEXTOS for e in estados)


def _renomear(caminho, antigo, novo):
    return ("substituir_trecho", {"caminho": caminho, "antigo": antigo, "novo": novo})


DEF = _renomear("a.py", "def somar(", "def adicionar(")
IMPORTA = _renomear("b.py", "import somar", "import adicionar")
CHAMA = _renomear("b.py", "somar(1", "adicionar(1")


def test_renome_pela_metade_nao_conclui(cfg, ctx, escrever):
    escrever("b.py", "from a import somar\n\nX = somar(1, 2)\n")
    modelo = Roteiro(usar(DEF), concluir(), usar(IMPORTA, CHAMA), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "renomeie somar para adicionar")
    assert (r.estado, r.chamadas) == ("concluida", 4)
    assert "b.py:3" in modelo.pedidos[2]["mensagens"][-1]["content"]


def test_renome_insistido_pela_metade_avisa(cfg, ctx, escrever):
    escrever("b.py", "from a import somar\n\nX = somar(1, 2)\n")
    modelo = Roteiro(usar(DEF), concluir(), concluir())
    r = executar_tarefa(modelo, cfg, ctx, "renomeie somar para adicionar")
    assert r.estado == "verificacao_falhou" and "b.py:1" in r.texto


def test_nao_deixa_passar_comando_recusado_como_feito(cfg, ctx):
    ctx.permissoes.confirmar = lambda _: "nao"
    modelo = Roteiro(usar(("executar", {"comando": ["python", "a.py"]})), concluir("Gerado."))
    r = executar_tarefa(modelo, cfg, ctx, "rode o a.py")
    assert "python a.py" in r.texto
