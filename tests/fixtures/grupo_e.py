"""Grupo E: criar um projeto pequeno. `livre`: arquivos novos são esperados.

`checagem` é uma conferência estática (`jasmim/medicao/checagens.py`). `executa` é o script do
gabarito que gera o arquivo binário. O pedido diz nomes e caminhos, para a correção achar.
"""

_CUSTOS = """categoria,descricao,valor
moradia,aluguel,1200
moradia,energia,180
alimentacao,mercado,900
transporte,combustivel,300
"""

_VENDAS = """produto,quantidade,valor
Resistor,100,25.0
Capacitor,40,32.5
Regulador,8,56.0
"""

_GERAR_XLSX = """import csv
from pathlib import Path

from openpyxl import Workbook

livro = Workbook()
plan = livro.active
with open("custos.csv", encoding="utf-8") as f:
    linhas = list(csv.DictReader(f))
plan.append(["categoria", "descricao", "valor"])
for x in linhas:
    plan.append([x["categoria"], x["descricao"], float(x["valor"])])
ultima = len(linhas) + 1
for nome in sorted({x["categoria"] for x in linhas}):
    plan.append([nome, "total", f'=SUMIF(A2:A{ultima},"{nome}",C2:C{ultima})'])
Path("saidas").mkdir(exist_ok=True)
livro.save("saidas/custos.xlsx")
"""

_GERAR_DOCX = """import csv
from pathlib import Path

from docx import Document

with open("vendas.csv", encoding="utf-8") as f:
    linhas = list(csv.reader(f))
doc = Document()
doc.add_heading("Relatório de vendas", 0)
tabela = doc.add_table(rows=len(linhas), cols=3)
for i, linha in enumerate(linhas):
    for j, valor in enumerate(linha):
        tabela.cell(i, j).text = valor
Path("saidas").mkdir(exist_ok=True)
doc.save("saidas/relatorio.docx")
"""

_DIGITOS = "".join(f"<button>{c}</button>" for c in "0123456789+-*/=C")
_CALCULADORA = f"""<!doctype html>
<meta charset="utf-8">
<title>Calculadora</title>
<input id="v" readonly>
<div id="teclas">{_DIGITOS}</div>
<script>
const v = document.getElementById("v");
document.getElementById("teclas").onclick = (e) => {{
  const t = e.target.textContent;
  if (t === "C") v.value = "";
  else if (t === "=") v.value = String(Function("return " + v.value)());
  else v.value += t;
}};
</script>
"""

_TAREFAS_PY = """import json
import sys
from pathlib import Path

ARQUIVO = Path("tarefas.json")


def main(argv):
    seco = "--dry-run" in argv
    argv = [a for a in argv if a != "--dry-run"]
    itens = json.loads(ARQUIVO.read_text(encoding="utf-8")) if ARQUIVO.exists() else []
    if argv[0] == "adicionar":
        itens.append({"texto": argv[1], "feito": False})
    elif argv[0] == "concluir":
        itens[int(argv[1]) - 1]["feito"] = True
    else:
        for n, item in enumerate(itens, 1):
            print(n, "[x]" if item["feito"] else "[ ]", item["texto"])
        return
    if not seco:
        ARQUIVO.write_text(json.dumps(itens), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
"""

_TESTE_TAREFAS = """import tarefas


def test_adicionar(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tarefas.main(["adicionar", "a"])
    tarefas.main(["listar"])
    assert "a" in capsys.readouterr().out
"""

_CONVERSOR = """def celsius_para_fahrenheit(c):
    return c * 9 / 5 + 32


def fahrenheit_para_celsius(f):
    return (f - 32) * 5 / 9


def km_para_milhas(km):
    return km / 1.609344
"""

_TESTE_CONVERSOR = """from conversor import celsius_para_fahrenheit


def test_fervura():
    assert celsius_para_fahrenheit(100) == 212
"""

TAREFAS = {
    "E01": {
        "pedido": "Crie um programa de terminal para lista de tarefas que salva em JSON. Use o "
        "arquivo tarefas.py, com os comandos adicionar TEXTO, listar e concluir NUMERO (a partir "
        "de 1), gravando em tarefas.json na pasta atual; com --dry-run antes do comando, nada é "
        "gravado. Inclua testes.",
        "arquivos": {},
        "livre": True,
        "testes_do_modelo": True,
        "ocultos": """import runpy
import sys
from pathlib import Path

PROGRAMA = str(Path(__file__).with_name("tarefas.py"))


def rodar(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["tarefas.py", *args])
    try:
        runpy.run_path(PROGRAMA, run_name="__main__")
    except SystemExit as fim:
        assert fim.code in (0, None), capsys.readouterr()
    return capsys.readouterr().out


def test_comandos(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rodar(monkeypatch, capsys, "--dry-run", "adicionar", "fantasma")
    assert not (tmp_path / "tarefas.json").exists()
    rodar(monkeypatch, capsys, "adicionar", "comprar solda")
    rodar(monkeypatch, capsys, "adicionar", "testar placa")
    antes = rodar(monkeypatch, capsys, "listar")
    assert "comprar solda" in antes and "testar placa" in antes and "fantasma" not in antes
    rodar(monkeypatch, capsys, "concluir", "1")
    assert rodar(monkeypatch, capsys, "listar") != antes
    assert (tmp_path / "tarefas.json").is_file()
""",
        "gabarito": {"tarefas.py": _TAREFAS_PY, "test_tarefas.py": _TESTE_TAREFAS},
    },
    "E02": {
        "pedido": "Gere uma planilha de custos mensais com totais por categoria. Use os dados de "
        "custos.csv e salve em saidas/custos.xlsx, com fórmulas de soma.",
        "arquivos": {"custos.csv": _CUSTOS},
        "livre": True,
        "checagem": "planilha",
        "dados": ["moradia", "alimentacao", "transporte"],
        "gabarito": {"gerar.py": _GERAR_XLSX},
        "executa": "gerar.py",
    },
    "E03": {
        "pedido": "Crie uma página HTML com uma calculadora simples. Salve como calculadora.html.",
        "arquivos": {},
        "livre": True,
        "checagem": "calculadora",
        "gabarito": {"calculadora.html": _CALCULADORA},
    },
    "E04": {
        "pedido": "Gere um documento Word com um relatório a partir de um arquivo de dados. Use "
        "vendas.csv e salve em saidas/relatorio.docx, com título e uma tabela com os dados.",
        "arquivos": {"vendas.csv": _VENDAS},
        "livre": True,
        "checagem": "documento",
        "dados": ["Resistor", "Capacitor", "Regulador"],
        "gabarito": {"gerar.py": _GERAR_DOCX},
        "executa": "gerar.py",
    },
    "E05": {
        "pedido": "Crie um pacote Python de conversão de unidades com testes. O pacote é "
        "conversor/, com celsius_para_fahrenheit(c), fahrenheit_para_celsius(f) e "
        "km_para_milhas(km) importáveis de conversor.",
        "arquivos": {},
        "livre": True,
        "testes_do_modelo": True,
        "ruff": True,
        "ocultos": """import pytest
from conversor import celsius_para_fahrenheit, fahrenheit_para_celsius, km_para_milhas


def test_conversoes():
    assert celsius_para_fahrenheit(0) == pytest.approx(32)
    assert fahrenheit_para_celsius(212) == pytest.approx(100)
    assert km_para_milhas(1.609344) == pytest.approx(1, rel=1e-3)
""",
        "gabarito": {
            "conversor/__init__.py": _CONVERSOR,
            "test_conversor.py": _TESTE_CONVERSOR,
        },
    },
}
