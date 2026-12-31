"""O renome pela metade do mini-projeto (teste no PC de 2026-12-31) e o comando desfazer."""

from fixtures.mini_projeto import criar
from test_orquestrador import Roteiro, concluir, usar

from jasmim.cli import main
from jasmim.config import carregar_config
from jasmim.ferramentas import criar_contexto
from jasmim.nucleo.orquestrador import executar_tarefa


def _trocar(caminho, antigo, novo):
    return usar(("substituir_trecho", {"caminho": caminho, "antigo": antigo, "novo": novo}))


DEFINICAO = _trocar("precos.py", "def calc_desc", "def calcular_desconto")
APELIDO = _trocar("loja.py", "import calc_desc", "import calcular_desconto as calc_desc")
PEDIDO = "renomeie a função calc_desc para calcular_desconto"


def _rodar(dados_tmp, pasta, *passos):
    criar(pasta)
    cfg = carregar_config()
    ctx = criar_contexto(cfg, pasta, confirmar=lambda _: "sim")
    modelo = Roteiro(*passos)
    r = executar_tarefa(modelo, cfg, ctx, PEDIDO)
    return r, [p["mensagens"][1]["content"] for p in modelo.pedidos]


def test_primeira_falha_ja_lista_os_dois_usos(dados_tmp, projeto):
    certo = usar(
        *(
            ("substituir_trecho", {"caminho": "loja.py", "antigo": a, "novo": n})
            for a, n in (
                ("import calc_desc", "import calcular_desconto"),
                ("sum(calc_desc(", "sum(calcular_desconto("),
            )
        )
    )
    r, pedidos = _rodar(dados_tmp, projeto, DEFINICAO, concluir(), certo, concluir())
    # o mini-projeto já traz o teste do calc.py falhando: é ressalva, não reprovação
    assert r.estado == "concluida_com_ressalvas" and r.ponto
    assert "loja.py:1:" in pedidos[2] and "loja.py:5:" in pedidos[2]


def test_apelido_recebe_instrucao_certa_e_desfazer_volta(dados_tmp, projeto, capsys):
    troca = _trocar("loja.py", "sum(calc_desc(", "sum(calcular_desconto(")
    sem_apelido = _trocar("loja.py", "calcular_desconto as calc_desc", "calcular_desconto")
    passos = (DEFINICAO, concluir(), APELIDO, concluir(), troca, sem_apelido, concluir())
    r, pedidos = _rodar(dados_tmp, projeto, *passos)
    assert r.estado == "concluida_com_ressalvas"
    assert "importe calcular_desconto sem 'as calc_desc'" in pedidos[4]
    assert "troque calc_desc por calcular_desconto" in pedidos[4]
    assert main(["desfazer", "--pasta", str(projeto), "--listar"]) == 0
    assert r.ponto in capsys.readouterr().out
    assert main(["desfazer", "--pasta", str(projeto), r.ponto]) == 0
    assert "def calc_desc" in (projeto / "precos.py").read_text(encoding="utf-8")
    assert "import calc_desc\n" in (projeto / "loja.py").read_text(encoding="utf-8")
    assert main(["desfazer", "--pasta", str(projeto)]) == 1


def test_apelido_legitimo_nao_reprova(dados_tmp, projeto, escrever):
    from jasmim.nucleo import orfas

    escrever("usa.py", "from math import floor as calc_desc\n\nX = calc_desc(1.5)\n")
    ctx = criar_contexto(carregar_config(), projeto)
    assert orfas.usos(ctx, {"calc_desc"}, {"calcular_desconto"}) == []
