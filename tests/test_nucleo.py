"""Esquemas, prompts, pacote de contexto, caderno, orçamento e heurísticas (sem modelo)."""

from datetime import date
from pathlib import Path

import jsonschema
import pytest
from casos_acao import EDICOES, INEDITOS, ORIGINAIS

from jasmim.config import carregar_config
from jasmim.ferramentas import MODULOS
from jasmim.nucleo import heuristicas
from jasmim.nucleo.caderno import Caderno, Observacao
from jasmim.nucleo.contexto import TETO_PACOTE, estimar_tokens, montar
from jasmim.nucleo.esquemas import CONSULTAS, DE_ACAO, esquema_acoes
from jasmim.nucleo.orcamento import Orcamento, Repeticao, estimativa_passo_s
from jasmim.nucleo.papeis import (
    AGENTE,
    CONVERSA,
    EDITOR,
    EXPLORADOR,
    PLANEJADOR,
    REVISOR,
    teto_tokens,
)
from jasmim.nucleo.prompts import PromptInvalido, Prompts, variaveis

PAPEIS = (AGENTE, PLANEJADOR, EXPLORADOR, EDITOR, REVISOR, CONVERSA)
RAIZ = Path(__file__).resolve().parents[1]


def _valido(acoes, dados):
    try:
        jsonschema.validate(dados, esquema_acoes(acoes))
    except jsonschema.ValidationError:
        return False
    return True


def test_ferramentas_divididas_entre_consulta_e_acao():
    # perguntar_usuario é a ação "perguntar"
    assert sorted((*CONSULTAS, *DE_ACAO, "perguntar_usuario")) == sorted(MODULOS)


def test_argumentos_sao_conferidos_pelo_esquema_de_cada_ferramenta():
    def usar(ferramenta, args):
        chamada = {"ferramenta": ferramenta, "args": args}
        return {"acao": "usar_ferramentas", "chamadas": [chamada]}

    assert _valido(AGENTE.acoes, usar("executar", {"comando": ["python", "-V"]}))
    assert not _valido(AGENTE.acoes, usar("executar", {"comando": "python -V"}))
    assert not _valido(AGENTE.acoes, usar("criar_arquivo", {"caminho": "a"}))
    assert not _valido(AGENTE.acoes, usar("ver", {"caminho": "a"}))  # consulta vai em precisa
    quatro = [{"ferramenta": "ver", "args": {}}] * 4
    assert not _valido(AGENTE.acoes, {"acao": "precisa", "consultas": quatro})


def test_conversa_nao_pode_escrever_nem_executar():
    chamada = {"ferramenta": "executar", "args": {"comando": ["x"]}}
    assert not _valido(CONVERSA.acoes, {"acao": "usar_ferramentas", "chamadas": [chamada]})
    assert _valido(CONVERSA.acoes, {"acao": "responder", "texto": "oi"})
    assert _valido(CONVERSA.acoes, {"acao": "oficina", "motivo": "precisa editar"})


def test_teto_de_tokens_depende_das_acoes_permitidas():
    cfg = carregar_config().tarefa
    assert teto_tokens(AGENTE.acoes, cfg) == 2048
    assert teto_tokens(PLANEJADOR.acoes, cfg) == 512
    assert teto_tokens(CONVERSA.acoes, cfg) == 1024


@pytest.mark.parametrize("idioma", ["pt", "en"])
def test_prefixo_identico_em_todos_os_papeis_e_pacote_no_teto(dados_tmp, idioma):
    prompts = Prompts(variaveis(carregar_config()), idioma=idioma)
    caderno = Caderno("p" * 4000)
    for n in range(20):
        caderno.anotar(Observacao(f"ver a{n}", "x" * 8000, True, str(n)))
    pacotes = [montar(prompts, p, caderno, hoje=date(2026, 12, 24)) for p in PAPEIS]
    assert len({p[0]["content"] for p in pacotes}) == 1
    assert [m["role"] for m in pacotes[0]] == ["system", "user"]
    assert estimar_tokens(pacotes[0][0]["content"]) <= 2000
    for sistema, usuario in pacotes:
        assert estimar_tokens(sistema["content"] + usuario["content"]) <= TETO_PACOTE + 100
    assert "{{" not in pacotes[0][0]["content"]


def test_prompts_nao_repetem_os_pedidos_dos_testes():
    textos = "".join(p.read_text(encoding="utf-8") for p in (RAIZ / "prompts").rglob("*.md"))
    textos = textos.lower()
    for caso in ORIGINAIS + INEDITOS:
        assert caso.pedido.lower().rstrip(".?") not in textos
    for nome in ["main.py", "notas.txt", "calcular_total", "executar_tarefa", "vendas.py"]:
        assert nome not in textos, nome
    for edicao in EDICOES:
        assert edicao.arquivo not in textos


def test_variavel_sem_valor_e_recusada():
    with pytest.raises(PromptInvalido):
        Prompts({}, idioma="pt").carregar("sistema")


def test_caderno_resume_o_antigo_e_mostra_o_recente():
    caderno = Caderno("arrumar")
    for n in range(4):
        caderno.anotar(Observacao(f"ver a{n}.py", f"linha{n}\n" * 400, True, f"s{n}"))
    texto = caderno.dinamica(1500)
    assert "linha3" in texto and "linha0" not in texto
    assert "- ver a0.py: ok" in texto
    assert caderno.visivel("s3") and not caderno.visivel("s0")


def test_observacao_grande_demais_e_cortada_no_meio():
    caderno = Caderno("x")
    caderno.anotar(Observacao("executar", "INICIO" + "a" * 50_000 + "FIM", False, "s"))
    texto = caderno.dinamica(1000)
    assert "INICIO" in texto and "FIM" in texto and len(texto) < 4500


def test_caderno_gravado_sem_segredos(projeto):
    caderno = Caderno("objetivo")
    caderno.anotar(Observacao("ver a", "chave AIza" + "a" * 35, True))
    caderno.tocar("a.py")
    caderno.gravar(projeto)
    texto = (projeto / ".agente" / "caderno.md").read_text(encoding="utf-8")
    assert "a.py" in texto and "AIza" not in texto
    assert "AIza" not in caderno.observacoes[0].texto


def test_orcamento_nao_conta_a_espera_do_usuario():
    agora = [0.0]
    orc = Orcamento(8, 100, 1000, relogio=lambda: agora[0])

    def demorar(_):
        agora[0] += 500
        return "sim"

    assert orc.pausando(demorar)({}) == "sim"
    assert orc.motivo_de_parada() is None and orc.restante_s() == 100
    agora[0] += 101
    assert orc.motivo_de_parada() == "orcamento_tempo"


def test_repeticao_zera_depois_de_uma_gravacao():
    r = Repeticao()
    a = r.assinatura("ver", {"caminho": "a"})
    r.registrar(a)
    assert r.repetida(a)
    r.mudou()
    assert not r.repetida(a)


def test_estimativa_pela_calibracao():
    calibracao = {"tok_s_geracao": 15.0, "prefixo": {"prompt_tokens": 900, "primeira_ms": 10000}}
    assert estimativa_passo_s(calibracao) == pytest.approx(20.0)
    assert estimativa_passo_s(None) is None


def test_heuristicas_do_modo_b(projeto, escrever):
    assert heuristicas.precisa_planejar(projeto, "ajuste")  # pasta sem código
    escrever("src/app.py", "def somar(a, b):\n    return a + b\n")
    assert not heuristicas.precisa_planejar(projeto, "corrija a função somar")
    assert heuristicas.precisa_planejar(projeto, "crie um programa de agenda")
    assert heuristicas.alvo_claro(projeto, "tem um bug no app.py")
    assert heuristicas.alvo_claro(projeto, "a função somar está errada")
    assert not heuristicas.alvo_claro(projeto, "o total sai errado")
    assert heuristicas.mudanca_grande(["a", "b", "c"], 1)
    assert heuristicas.mudanca_grande(["a"], 41)
    assert not heuristicas.mudanca_grande(["a", "b"], 40)
