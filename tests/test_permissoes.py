import pytest

from jasmim.eventos import Emissor
from jasmim.execucao.parcial import IsoladorParcial
from jasmim.execucao.permissoes import Permissoes
from jasmim.ferramentas import Contexto, usar

CRIAR = ("criar_arquivo", {"caminho": "a.txt", "conteudo": "x"})
RODAR = ("executar", {"comando": ["python", "-c", "print(1)"]})


def _ctx(projeto, nivel, resposta=None, isolador=None):
    emissor, eventos, pedidos = Emissor(), [], []
    emissor.assinar(eventos.append)

    def confirmar(pedido):
        pedidos.append(pedido)
        return resposta

    ctx = Contexto(
        projeto,
        emissor=emissor,
        permissoes=Permissoes(nivel, confirmar if resposta else None),
        criar_isolador=lambda: isolador or IsoladorParcial(),
    )
    return ctx, eventos, pedidos


def test_so_leitura_recusa_escrita_e_execucao(projeto):
    ctx, _, pedidos = _ctx(projeto, "leitura", "sim")
    for nome, args in (CRIAR, RODAR):
        assert usar(ctx, nome, args).codigo_erro == "so_leitura"
    assert usar(ctx, "ver", {}).ok and not pedidos and not (projeto / "a.txt").exists()


@pytest.mark.parametrize("resposta", ["nao", "talvez", None])
def test_perguntar_sem_sim_nao_faz_nada(projeto, resposta):
    ctx, eventos, _ = _ctx(projeto, "perguntar", resposta)
    assert usar(ctx, *CRIAR).codigo_erro == "recusado"
    assert not (projeto / "a.txt").exists()
    tipos = [e.tipo for e in eventos]
    assert tipos == ["etapa_iniciada", "pedido_confirmacao", "erro", "etapa_concluida"]


def test_perguntar_com_sim_emite_o_pedido(projeto):
    ctx, eventos, pedidos = _ctx(projeto, "perguntar", "sim")
    assert usar(ctx, *CRIAR).ok
    assert pedidos[0]["acao"] == "criar_arquivo" and "a.txt" in pedidos[0]["descricao"]
    assert eventos[-1].tipo == "etapa_concluida" and eventos[-1].dados["estado"] == "ok"


def test_automatico_nao_pergunta_para_escrever(projeto):
    ctx, _, pedidos = _ctx(projeto, "automatico", "sim")
    assert usar(ctx, *CRIAR).ok and not pedidos


def test_sem_isolamento_total_pede_confirmacao_mesmo_no_automatico(projeto):
    ctx, _, pedidos = _ctx(projeto, "automatico", "sim")
    assert usar(ctx, *RODAR).ok
    assert pedidos[0]["acao"] == "executar_sem_isolamento"
    assert "ATENÇÃO" in pedidos[0]["descricao"]


def test_configuracao_pode_mandar_recusar(projeto):
    isolador = IsoladorParcial()
    isolador.permitido = False
    ctx, _, pedidos = _ctx(projeto, "automatico", "sim", isolador)
    assert usar(ctx, *RODAR).codigo_erro == "sem_isolamento" and not pedidos


def test_instalar_pacotes_e_recusado(projeto):
    ctx, _, pedidos = _ctx(projeto, "automatico", "sim")
    for comando in (
        ["pip", "install", "requests"],
        ["python", "-m", "pip", "install", "x"],
        ["cmd", "/c", "npm i left-pad"],
        ["winget", "install", "Git.Git"],
    ):
        assert usar(ctx, "executar", {"comando": comando}).codigo_erro == "instalacao_recusada"
    assert not pedidos


def test_python_install_py_nao_e_instalacao():
    from jasmim.execucao.pacotes import instala_pacotes

    assert not instala_pacotes(["python", "install.py"])
    assert not instala_pacotes(["python", "-m", "pip", "list"])
    assert not instala_pacotes(["python", "-m", "pytest", "-q"])


def test_pasta_do_usuario_nao_e_projeto(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", classmethod(lambda cls: tmp_path))
    ctx, _, _ = _ctx(tmp_path, "automatico", "sim")
    assert usar(ctx, *RODAR).codigo_erro == "projeto_amplo"
