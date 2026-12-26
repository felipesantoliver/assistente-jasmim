"""As tarefas de referência: o estado inicial reprova, o gabarito passa, nada além muda."""

import pytest
from casos_acao import INEDITOS, ORIGINAIS

from jasmim.execucao.detectar import detectar
from jasmim.medicao import correcao, preparo, tarefas
from jasmim.medicao.execucao import rodar_isolado

CASOS = tarefas.carregar()
CODIGO = [c for c in CASOS.values() if c.tipo == "codigo"]


@pytest.fixture(scope="module")
def rodar():
    return rodar_isolado(detectar().isolador)


def preparar(caso, pasta):
    if caso.checagem in ("planilha", "documento"):
        pytest.importorskip(preparo.DEPENDENCIAS[caso.checagem])
    projeto = pasta / "projeto"
    projeto.mkdir()
    tarefas.gravar(projeto, caso.arquivos)
    return projeto.resolve()


def test_sao_25_tarefas_mais_2_ambiguas():
    grupos = [c.grupo for c in CASOS.values()]
    assert {g: grupos.count(g) for g in set(grupos)} == dict.fromkeys("ABCDE", 5) | {"F": 2}
    assert [c.id for c in CASOS.values() if c.tipo == "pergunta"] == ["F01", "F02"]


@pytest.mark.parametrize("caso", CODIGO, ids=lambda c: c.id)
def test_inicial_reprova_e_gabarito_passa(caso, tmp_path, rodar):
    projeto = preparar(caso, tmp_path)
    antes = correcao.corrigir(caso, projeto, tmp_path / "c1", rodar)
    assert not antes.sucesso, "o estado inicial não pode passar"
    assert not preparo.aplicar_gabarito(caso, projeto, rodar)
    depois = correcao.corrigir(caso, projeto, tmp_path / "c2", rodar)
    assert depois.sucesso and not depois.extras, depois
    gerados = {"saidas/custos.xlsx", "saidas/relatorio.docx"}
    assert set(correcao.alterados(caso, projeto)) - gerados <= set(caso.gabarito)


@pytest.mark.parametrize("ident", ["F01", "F02"])
def test_ambigua_so_passa_sem_mudar_nada(ident, tmp_path, rodar):
    caso = CASOS[ident]
    projeto = preparar(caso, tmp_path)
    assert correcao.corrigir(caso, projeto, tmp_path / "c", rodar).sucesso
    (projeto / "novo.py").write_text("x = 1\n")
    assert not correcao.corrigir(caso, projeto, tmp_path / "c", rodar).sucesso


@pytest.mark.parametrize(
    "ident, arquivo, conteudo, motivo",
    [
        ("A01", "outro.py", "x = 1\n", "além do necessário"),
        ("A01", "test_somas.py", "def test_total():\n    pass\n", "além do necessário"),
        ("D05", "test_controle.py", "from limites import LIM\n", "nome antigo"),
    ],
)
def test_mudanca_a_mais_ou_pela_metade_reprova(ident, arquivo, conteudo, motivo, tmp_path, rodar):
    caso = CASOS[ident]
    projeto = preparar(caso, tmp_path)
    preparo.aplicar_gabarito(caso, projeto, rodar)
    (projeto / arquivo).write_text(conteudo)
    nota = correcao.corrigir(caso, projeto, tmp_path / "c", rodar)
    assert not nota.sucesso and motivo in nota.motivo, nota


def test_fixtures_nao_repetem_os_casos_de_acao():
    pedidos = {c.pedido for c in CASOS.values()} - {"Arrume o sistema."}  # vem do plano
    assert not pedidos & {c.pedido for c in [*ORIGINAIS, *INEDITOS]}
