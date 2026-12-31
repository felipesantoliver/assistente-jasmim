"""Tentativas de correção, desfazer e decisão do usuário, com um modelo de roteiro."""

import pytest
from restaurador_falso import RestauradorFalso
from test_orquestrador import Roteiro, concluir, usar

from jasmim.config import carregar_config
from jasmim.eventos import Emissor
from jasmim.ferramentas import criar_contexto
from jasmim.nucleo.orquestrador import executar_tarefa
from jasmim.restauracao import SemRestaurador

BOM = "def somar(a, b):\n    return a - b\n"


def trocar(antigo, novo):
    return usar(("substituir_trecho", {"caminho": "a.py", "antigo": antigo, "novo": novo}))


QUEBRA = trocar("a - b", "a +")
AINDA_1 = trocar("a +", "a + +")
AINDA_2 = trocar("a + +", "a + + +")
CONSERTA = trocar("a +", "a + b")
NOVA = trocar("a - b", "a + b")  # só funciona se o arquivo tiver voltado ao original
NOVA_RUIM = trocar("a - b", "a *")


@pytest.fixture
def cfg(dados_tmp):
    return carregar_config()


@pytest.fixture
def ctx(cfg, projeto, escrever):
    escrever("a.py", BOM)
    emissor = Emissor()
    contexto = criar_contexto(cfg, projeto, emissor=emissor, confirmar=lambda _: "sim")
    contexto.eventos = []
    emissor.assinar(contexto.eventos.append)
    return contexto


def _ler(projeto):
    return (projeto / "a.py").read_text(encoding="utf-8")


def _rodar(cfg, ctx, *respostas, **extras):
    modelo = Roteiro(*respostas)
    r = executar_tarefa(modelo, cfg, ctx, "a soma está errada", **extras)
    assert modelo.respostas == []
    return r, [p["mensagens"][1]["content"] for p in modelo.pedidos]


def test_correcao_na_primeira_tentativa(cfg, ctx, projeto):
    r, pedidos = _rodar(cfg, ctx, QUEBRA, concluir(), CONSERTA, concluir())
    assert r.estado == "concluida" and "a + b" in _ler(projeto)
    assert "tentativa 1 de 3" in pedidos[2] and "Etapa: sintaxe" in pedidos[2]
    assert "a.py:2" in pedidos[3]  # o erro continua no pacote até concluir


def test_correcao_na_segunda_leva_o_erro_anterior(cfg, ctx):
    passos = (QUEBRA, concluir(), AINDA_1, concluir())
    r, pedidos = _rodar(cfg, ctx, *passos, trocar("a + +", "a + b"), concluir())
    assert r.estado == "concluida"
    assert "tentativa 2 de 3" in pedidos[4] and "1. sintaxe:" in pedidos[4]


def test_terceira_desfaz_e_tenta_outra_abordagem(cfg, ctx, projeto, escrever):
    escrever("b.py", "from a import somar\n\nX = somar(1, 2)\n")
    restaurador = RestauradorFalso(projeto)
    passos = (QUEBRA, concluir(), AINDA_1, concluir(), AINDA_2, concluir(), NOVA, concluir())
    r, pedidos = _rodar(cfg, ctx, *passos, restaurador=restaurador)
    assert (r.estado, restaurador.vezes) == ("concluida", 1)
    assert "a + b" in _ler(projeto)
    assert "foi desfeita" in pedidos[6] and "b.py:3" in pedidos[6]  # busca ampliada
    assert "return a + + +" not in pedidos[6]  # o estado da abordagem velha não vai junto


def test_falha_definitiva_pergunta_e_desfaz(cfg, ctx, projeto):
    perguntas = []
    ctx.responder = lambda p: perguntas.append(p) or "Desfazer as alterações"
    restaurador = RestauradorFalso(projeto)
    passos = (QUEBRA, concluir(), AINDA_1, concluir(), AINDA_2, concluir(), NOVA_RUIM, concluir())
    r, _ = _rodar(cfg, ctx, *passos, restaurador=restaurador)
    assert r.estado == "verificacao_falhou" and "Alterações desfeitas" in r.texto
    assert perguntas[0]["opcoes"] == [
        "Manter as alterações",
        "Ver detalhes",
        "Desfazer as alterações",
    ]
    assert "pergunta" in [e.tipo for e in ctx.eventos]
    assert _ler(projeto) == BOM and r.arquivos == []


def test_sem_restaurador_para_depois_de_duas_correcoes(cfg, ctx, projeto):
    ctx.responder = lambda _: "Ver detalhes"
    passos = (QUEBRA, concluir(), AINDA_1, concluir(), AINDA_2, concluir())
    r, _ = _rodar(cfg, ctx, *passos, restaurador=SemRestaurador())
    assert r.estado == "verificacao_falhou" and r.arquivos == ["a.py"]
    assert "Ainda não sei desfazer" in r.texto and "[sintaxe]" in r.texto


def test_sem_quem_responda_as_opcoes_vao_no_texto(cfg, ctx):
    passos = (QUEBRA, concluir(), concluir(), concluir())
    r, _ = _rodar(cfg, ctx, *passos, restaurador=SemRestaurador())
    assert "- Manter as alterações\n- Ver detalhes" in r.texto


def test_desfazer_que_falha_nao_comeca_outra_abordagem(cfg, ctx, projeto):
    restaurador = RestauradorFalso(projeto, falha=True)
    passos = (QUEBRA, concluir(), concluir(), concluir())
    r, _ = _rodar(cfg, ctx, *passos, restaurador=restaurador)
    assert (r.estado, restaurador.vezes) == ("verificacao_falhou", 1)


def test_limite_de_chamadas_na_correcao_passa_a_outra_abordagem(cfg, ctx, projeto, escrever):
    for n in range(6):
        escrever(f"c{n}.py")
    leituras = [
        {"acao": "precisa", "consultas": [{"ferramenta": "ver", "args": {"caminho": f"c{n}.py"}}]}
        for n in range(6)
    ]
    restaurador = RestauradorFalso(projeto)
    r, _ = _rodar(
        cfg, ctx, QUEBRA, concluir(), *leituras, NOVA, concluir(), restaurador=restaurador
    )
    assert (r.estado, r.chamadas, restaurador.vezes) == ("concluida", 10, 1)


def test_parada_nao_recuperavel_na_correcao_nao_e_sucesso(cfg, ctx):
    pergunta = {"acao": "perguntar", "pergunta": "Qual?", "opcoes": ["um", "dois"]}
    r, _ = _rodar(cfg, ctx, QUEBRA, concluir(), pergunta)
    assert r.estado == "pergunta" and "[sintaxe]" in r.texto and "não foram verificadas" in r.texto


def test_arquivo_gravado_por_executar_e_verificado(cfg, ctx, projeto):
    codigo = "open('novo.py', 'w').write('def (:')"
    roda = usar(("executar", {"comando": ["python", "-c", codigo]}))
    conserta = usar(("executar", {"comando": ["python", "-c", "open('novo.py','w').write('')"]}))
    r, pedidos = _rodar(cfg, ctx, roda, concluir(), conserta, concluir())
    assert r.estado == "concluida" and r.arquivos == ["novo.py"]
    assert "novo.py:1" in pedidos[2]


def test_teste_que_ja_falhava_gera_um_aviso_ao_agente(cfg, ctx, escrever):
    teste = "from a import somar\n\n\ndef test_somar():\n    assert somar(1, 2) == 3\n"
    escrever("test_a.py", teste)
    errado = trocar("a - b", "a * b")
    certo = trocar("a * b", "a + b")
    r, pedidos = _rodar(cfg, ctx, errado, concluir(), certo, concluir())
    assert r.estado == "concluida" and "test_a.py::test_somar" in pedidos[2]


def test_cancelamento_devolve_as_perguntas_ao_normal(cfg, ctx):
    original = ctx.permissoes.confirmar
    with pytest.raises(KeyboardInterrupt):
        executar_tarefa(Roteiro(QUEBRA, KeyboardInterrupt()), cfg, ctx, "troque")
    assert ctx.permissoes.confirmar is original


def test_nova_abordagem_sem_mudar_nada_nao_e_sucesso(cfg, ctx, projeto):
    restaurador = RestauradorFalso(projeto)
    passos = (QUEBRA, concluir(), concluir(), concluir(), concluir("Feito."))
    r, _ = _rodar(cfg, ctx, *passos, restaurador=restaurador)
    assert r.estado == "verificacao_falhou" and "sem deixar nenhuma alteração" in r.texto
    assert _ler(projeto) == BOM
