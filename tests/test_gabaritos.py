"""Validação dos gabaritos das 25 tarefas de referência e dos 2 pedidos ambíguos.

Para cada tarefa: (1) o estado inicial falha no teste correspondente; (2) aplicar o
gabarito faz o teste passar; (3) nada além do esperado foi alterado.
"""

from __future__ import annotations

from importlib.util import find_spec

import pytest

from jasmim.medicao import avaliacao
from jasmim.medicao.tarefas import (
    Tarefa,
    alterados_entre,
    aplicar_gabarito,
    carregar_ambiguos,
    carregar_tarefas,
    casa,
    materializar,
    snapshot,
)

IDS_ESPERADOS = [f"{g}0{n}" for g in "ABCDE" for n in range(1, 6)]
TAREFAS = carregar_tarefas()
AMBIGUOS = carregar_ambiguos()


def _requisitos(tarefa: Tarefa) -> None:
    for modulo in tarefa.requer:
        if find_spec(modulo) is None:
            pytest.skip(f"falta a biblioteca {modulo} (extra 'medicao')")


@pytest.fixture(scope="module")
def finais(tmp_path_factory):
    """Projeto com o gabarito aplicado, calculado uma vez por tarefa."""
    cache: dict[str, tuple] = {}

    def obter(tarefa: Tarefa):
        if tarefa.id not in cache:
            pasta = tmp_path_factory.mktemp(tarefa.id) / "p"
            materializar(tarefa, pasta)
            antes = snapshot(pasta)
            aplicar_gabarito(tarefa, pasta)
            cache[tarefa.id] = (pasta, antes, snapshot(pasta))
        return cache[tarefa.id]

    return obter


def test_conjunto_de_referencia_tem_as_25_tarefas():
    assert [t.id for t in TAREFAS] == IDS_ESPERADOS
    assert len({t.pedido for t in TAREFAS}) == 25


def test_ambiguos_sao_dois_e_ficam_fora_das_25():
    assert len(AMBIGUOS) == 2
    assert {t.id for t in AMBIGUOS}.isdisjoint(IDS_ESPERADOS)
    assert all(t.correto == "perguntar" and not t.gabarito for t in AMBIGUOS)
    assert all(t.conjunto == "ambiguo" for t in AMBIGUOS)
    assert all(t.conjunto == "referencia" for t in TAREFAS)


@pytest.mark.parametrize("tarefa", TAREFAS, ids=lambda t: t.id)
def test_estado_inicial_falha_no_teste_da_tarefa(tarefa, tmp_path):
    _requisitos(tarefa)
    pasta = tmp_path / "p"
    materializar(tarefa, pasta)
    ok, saida = avaliacao.rodar_com_aceitacao(tarefa, pasta)
    assert not ok, f"{tarefa.id}: o estado inicial já passa\n{saida[-400:]}"


@pytest.mark.parametrize("tarefa", TAREFAS, ids=lambda t: t.id)
def test_gabarito_passa_em_todos_os_criterios(tarefa, finais):
    _requisitos(tarefa)
    pasta, antes, _ = finais(tarefa)
    resultado = avaliacao.avaliar(tarefa, pasta, antes)
    assert resultado.sucesso, f"{tarefa.id}: {resultado.detalhe}"


@pytest.mark.parametrize("tarefa", TAREFAS, ids=lambda t: t.id)
def test_gabarito_altera_so_o_esperado(tarefa, finais):
    _requisitos(tarefa)
    _, antes, depois = finais(tarefa)
    alterados = alterados_entre(antes, depois)
    previstos = set(tarefa.gabarito)
    assert previstos <= set(alterados), (
        f"entrada do gabarito sem efeito: {previstos - set(alterados)}"
    )
    inesperados = [c for c in alterados if c not in previstos and not casa(c, tarefa.gera)]
    assert not inesperados, f"{tarefa.id}: alterações inesperadas {inesperados}"


@pytest.mark.parametrize("tarefa", AMBIGUOS, ids=lambda t: t.id)
def test_ambiguo_parte_de_projeto_saudavel_e_nao_autoriza_mudancas(tarefa, tmp_path):
    pasta = tmp_path / "p"
    materializar(tarefa, pasta)
    ok, saida = avaliacao.rodar_com_aceitacao(tarefa, pasta)
    assert ok, saida[-400:]
    assert tarefa.alteraveis == ()


def test_alteracao_inesperada_e_detectada(finais):
    tarefa = next(t for t in TAREFAS if t.id == "A01")
    pasta, antes, _ = finais(tarefa)
    (pasta / "extra.txt").write_text("lixo", encoding="utf-8")
    try:
        resultado = avaliacao.avaliar(tarefa, pasta, antes)
    finally:
        (pasta / "extra.txt").unlink()
    assert not resultado.sucesso and resultado.arquivos_extras == ("extra.txt",)


def test_quebrar_o_que_devia_ficar_e_detectado(finais):
    tarefa = next(t for t in TAREFAS if t.id == "D04")
    pasta, antes, _ = finais(tarefa)
    caminho = pasta / "app.py"
    original = caminho.read_text(encoding="utf-8")
    caminho.write_text(
        original.replace("Config().salvar()", "Config().exportar()"), encoding="utf-8"
    )
    try:
        resultado = avaliacao.avaliar(tarefa, pasta, antes)
    finally:
        caminho.write_text(original, encoding="utf-8")
    assert not resultado.criterios_ok and not resultado.sucesso


def test_apagar_teste_e_detectado(finais):
    tarefa = next(t for t in TAREFAS if t.id == "A04")
    pasta, antes, _ = finais(tarefa)
    caminho = pasta / "tests" / "test_busca.py"
    original = caminho.read_text(encoding="utf-8")
    caminho.unlink()
    try:
        resultado = avaliacao.avaliar(tarefa, pasta, antes)
    finally:
        caminho.write_text(original, encoding="utf-8")
    assert not resultado.criterios_ok
