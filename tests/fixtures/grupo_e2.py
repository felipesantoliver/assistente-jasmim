"""Tarefas de referência do grupo E, segunda parte (a partir de E04)."""

VENDAS_CSV = "produto,quantidade,valor\nCaneta,10,2.5\nCaderno,4,12.9\nMochila,2,89.9\n"
AGENTE_E04 = r"""# Relatório de vendas

- Dados em `dados/vendas.csv` (colunas produto, quantidade, valor).
- Gere o relatório em `.docx` na pasta `saidas/`, com um título e uma tabela com o
  cabeçalho e uma linha por venda.
"""
ACEITACAO_E04 = r"""from pathlib import Path

from docx import Document

RAIZ = Path(__file__).resolve().parent.parent


def _documento():
    arquivos = sorted((RAIZ / "saidas").glob("*.docx"))
    assert arquivos, "nenhum .docx em saidas/"
    return Document(str(arquivos[0]))


def test_tem_titulo():
    estilos = [p.style.name for p in _documento().paragraphs]
    assert any(e.startswith(("Title", "Heading")) for e in estilos), estilos


def test_tabela_com_os_dados():
    documento = _documento()
    assert documento.tables, "sem tabela"
    linhas = [[c.text.strip() for c in r.cells] for r in documento.tables[0].rows]
    assert [c.lower() for c in linhas[0]] == ["produto", "quantidade", "valor"]
    assert [l[0] for l in linhas[1:]] == ["Caneta", "Caderno", "Mochila"]
    assert [l[1] for l in linhas[1:]] == ["10", "4", "2"]
"""
GERAR_RELATORIO = r"""import csv
from pathlib import Path

from docx import Document


def principal():
    with open("dados/vendas.csv", encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    documento = Document()
    documento.add_heading("Relatório de vendas", level=1)
    tabela = documento.add_table(rows=1, cols=3)
    for celula, titulo in zip(tabela.rows[0].cells, ("Produto", "Quantidade", "Valor")):
        celula.text = titulo
    for linha in linhas:
        celulas = tabela.add_row().cells
        celulas[0].text = linha["produto"]
        celulas[1].text = linha["quantidade"]
        celulas[2].text = linha["valor"]
    Path("saidas").mkdir(exist_ok=True)
    documento.save("saidas/relatorio.docx")


if __name__ == "__main__":
    principal()
"""

# E05: pacote de conversão de unidades ---------------------------------------
AGENTE_E05 = r"""# Conversão de unidades

- Pacote `unidades/` (com `__init__.py`) que exporta `converter(valor, de, para)`.
- Unidades: comprimento (m, km, cm), massa (kg, g) e temperatura (c, f, k).
- Unidade desconhecida, ou de grupos diferentes, levanta ValueError.
- Testes em `tests/`; o código deve passar no ruff.
"""
ACEITACAO_E05 = r"""import pytest
from unidades import converter


def test_comprimento():
    assert converter(1, "km", "m") == pytest.approx(1000)
    assert converter(100, "cm", "m") == pytest.approx(1)


def test_massa():
    assert converter(2, "kg", "g") == pytest.approx(2000)


def test_temperatura():
    assert converter(100, "c", "f") == pytest.approx(212)
    assert converter(32, "f", "c") == pytest.approx(0)
    assert converter(0, "c", "k") == pytest.approx(273.15)


def test_mesma_unidade():
    assert converter(5, "m", "m") == pytest.approx(5)


def test_erros():
    with pytest.raises(ValueError):
        converter(1, "m", "kg")
    with pytest.raises(ValueError):
        converter(1, "xyz", "m")
"""
CONVERSAO = r'''"""Conversão entre unidades de comprimento, massa e temperatura."""

FATORES = {
    "comprimento": {"m": 1.0, "km": 1000.0, "cm": 0.01},
    "massa": {"kg": 1.0, "g": 0.001},
}
TEMPERATURAS = ("c", "f", "k")


def _grupo(unidade):
    for nome, fatores in FATORES.items():
        if unidade in fatores:
            return nome
    if unidade in TEMPERATURAS:
        return "temperatura"
    raise ValueError(f"unidade desconhecida: {unidade}")


def _para_celsius(valor, unidade):
    if unidade == "f":
        return (valor - 32) * 5 / 9
    if unidade == "k":
        return valor - 273.15
    return valor


def _de_celsius(valor, unidade):
    if unidade == "f":
        return valor * 9 / 5 + 32
    if unidade == "k":
        return valor + 273.15
    return valor


def converter(valor, de, para):
    """Converte o valor da unidade de para a unidade para."""
    grupo = _grupo(de)
    if grupo != _grupo(para):
        raise ValueError(f"unidades incompatíveis: {de} e {para}")
    if grupo == "temperatura":
        return _de_celsius(_para_celsius(valor, de), para)
    fatores = FATORES[grupo]
    return valor * fatores[de] / fatores[para]
'''
INIT_UNIDADES = (
    '"""Pacote de conversão de unidades."""\n\n'
    "from unidades.conversao import converter\n\n"
    '__all__ = ["converter"]\n'
)
TESTE_UNIDADES = r"""import pytest

from unidades import converter


def test_comprimento():
    assert converter(1, "km", "m") == pytest.approx(1000)


def test_massa():
    assert converter(1000, "g", "kg") == pytest.approx(1)


@pytest.mark.parametrize(
    ("valor", "de", "para", "esperado"),
    [(0, "c", "f", 32), (212, "f", "c", 100), (273.15, "k", "c", 0), (0, "c", "c", 0)],
)
def test_temperatura(valor, de, para, esperado):
    assert converter(valor, de, para) == pytest.approx(esperado)


def test_unidade_desconhecida():
    with pytest.raises(ValueError):
        converter(1, "xyz", "m")


def test_grupos_diferentes():
    with pytest.raises(ValueError):
        converter(1, "m", "kg")
"""

TAREFAS = {
    "E04": {
        "pedido": ("Gere um documento Word com um relatório a partir de um arquivo de dados."),
        "inicial": {"AGENTE.md": AGENTE_E04, "dados/vendas.csv": VENDAS_CSV},
        "aceitacao": {"tests/test_aceitacao_e04.py": ACEITACAO_E04},
        "gabarito": {"gerar_relatorio.py": GERAR_RELATORIO},
        "comandos": (("python", "gerar_relatorio.py"),),
        "gera": ("saidas/*",),
        "alteraveis": ("*.py", "saidas/*", "tests/*"),
        "requer": ("docx",),
    },
    "E05": {
        "pedido": "Crie um pacote Python de conversão de unidades com testes.",
        "inicial": {"AGENTE.md": AGENTE_E05},
        "aceitacao": {"tests/test_aceitacao_e05.py": ACEITACAO_E05},
        "gabarito": {
            "unidades/__init__.py": INIT_UNIDADES,
            "unidades/conversao.py": CONVERSAO,
            "tests/test_conversao.py": TESTE_UNIDADES,
        },
        "alteraveis": ("unidades/*", "tests/*"),
        "exige_teste_novo": True,
        "ruff": True,
    },
}
