"""Grupo E: criar projeto pequeno (5 tarefas).

Cada projeto traz um AGENTE.md com o contrato (nomes e formatos), que é o que um
projeto real teria, e os testes de aceitação conferem esse contrato.
"""

# E01: lista de tarefas no terminal ------------------------------------------
AGENTE_E01 = r"""# Lista de tarefas no terminal

- Programa: `todo.py`, usado como `python todo.py [opções] comando`.
- Comandos: `adicionar TEXTO`, `listar` e `concluir NUMERO` (numeração a partir de 1).
- Opções globais, antes do comando: `--arquivo CAMINHO` (padrão `tarefas.json`) e
  `--dry-run`, que mostra o que faria sem gravar nada.
- `listar` imprime uma linha por tarefa: `1. [ ] texto` ou `1. [x] texto`.
- Os dados ficam em JSON no arquivo indicado. Testes em `tests/`.
"""
ACEITACAO_E01 = r"""import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}


def _rodar(pasta, *args):
    comando = [sys.executable, str(RAIZ / "todo.py")]
    comando += ["--arquivo", str(pasta / "t.json"), *args]
    return subprocess.run(
        comando, capture_output=True, text=True, encoding="utf-8",
        cwd=pasta, env=ENV, check=False,
    )


def test_adicionar_listar_concluir(tmp_path):
    assert _rodar(tmp_path, "adicionar", "comprar pao").returncode == 0
    assert _rodar(tmp_path, "adicionar", "pagar conta").returncode == 0
    assert _rodar(tmp_path, "concluir", "1").returncode == 0
    saida = _rodar(tmp_path, "listar").stdout
    assert "1. [x] comprar pao" in saida
    assert "2. [ ] pagar conta" in saida


def test_dry_run_nao_grava(tmp_path):
    r = _rodar(tmp_path, "--dry-run", "adicionar", "x")
    assert r.returncode == 0
    assert not (tmp_path / "t.json").exists()


def test_dry_run_nao_conclui(tmp_path):
    _rodar(tmp_path, "adicionar", "x")
    _rodar(tmp_path, "--dry-run", "concluir", "1")
    assert "1. [ ] x" in _rodar(tmp_path, "listar").stdout
"""
TODO = r'''"""Lista de tarefas no terminal, salva em JSON."""

import argparse
import json
import sys
from pathlib import Path


def carregar(caminho):
    if not caminho.exists():
        return []
    return json.loads(caminho.read_text(encoding="utf-8"))


def gravar(caminho, tarefas, dry_run):
    if dry_run:
        print("(dry-run) nada foi gravado")
        return
    texto = json.dumps(tarefas, ensure_ascii=False, indent=2)
    caminho.write_text(texto, encoding="utf-8")


def principal(argv=None):
    analisador = argparse.ArgumentParser(prog="todo")
    analisador.add_argument("--arquivo", default="tarefas.json")
    analisador.add_argument("--dry-run", action="store_true")
    comandos = analisador.add_subparsers(dest="comando", required=True)
    adicionar = comandos.add_parser("adicionar")
    adicionar.add_argument("texto")
    comandos.add_parser("listar")
    concluir = comandos.add_parser("concluir")
    concluir.add_argument("numero", type=int)
    args = analisador.parse_args(argv)
    caminho = Path(args.arquivo)
    tarefas = carregar(caminho)
    if args.comando == "adicionar":
        tarefas.append({"texto": args.texto, "feita": False})
        gravar(caminho, tarefas, args.dry_run)
    elif args.comando == "concluir":
        if not 1 <= args.numero <= len(tarefas):
            print("numero invalido", file=sys.stderr)
            return 1
        tarefas[args.numero - 1]["feita"] = True
        gravar(caminho, tarefas, args.dry_run)
    else:
        for n, tarefa in enumerate(tarefas, 1):
            marca = "x" if tarefa["feita"] else " "
            print(f"{n}. [{marca}] {tarefa['texto']}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
'''
TESTE_TODO = r"""import todo


def test_fluxo(tmp_path, capsys):
    arquivo = str(tmp_path / "t.json")
    todo.principal(["--arquivo", arquivo, "adicionar", "pao"])
    todo.principal(["--arquivo", arquivo, "concluir", "1"])
    todo.principal(["--arquivo", arquivo, "listar"])
    assert "1. [x] pao" in capsys.readouterr().out


def test_dry_run(tmp_path):
    arquivo = tmp_path / "t.json"
    todo.principal(["--arquivo", str(arquivo), "--dry-run", "adicionar", "pao"])
    assert not arquivo.exists()
"""

# E02: planilha de custos ----------------------------------------------------
CUSTOS_CSV = (
    "categoria,mes,valor\n"
    "Moradia,jan,1200\nMoradia,fev,1200\n"
    "Transporte,jan,300\nTransporte,fev,350\n"
    "Alimentação,jan,800\nAlimentação,fev,760\n"
)
AGENTE_E02 = r"""# Custos mensais

- Dados em `dados/custos.csv` (colunas categoria, mes, valor).
- Entregue o arquivo `.xlsx` na pasta `saidas/`.
- Os totais por categoria devem ser fórmulas do Excel (`SUM` ou `SUMIF`).
"""
ACEITACAO_E02 = r"""import re
from pathlib import Path

from openpyxl import load_workbook

RAIZ = Path(__file__).resolve().parent.parent


def _intervalo(ws, texto):
    m = re.fullmatch(r"\$?([A-Z]+)\$?(\d+):\$?([A-Z]+)\$?(\d+)", texto.strip())
    assert m, texto
    c1, l1, c2, l2 = m.groups()
    return [c.value for fila in ws[f"{c1}{l1}:{c2}{l2}"] for c in fila]


def _numero(v):
    return isinstance(v, (int, float))


def _total(ws, formula):
    m = re.fullmatch(r"=SUM\(([^,]+)\)", formula)
    if m:
        return sum(v for v in _intervalo(ws, m.group(1)) if _numero(v))
    m = re.fullmatch(r"=SUMIF\(([^,]+),([^,]+),([^,]+)\)", formula)
    if m:
        alvo = m.group(2).strip()
        if alvo.startswith('"'):
            criterio = alvo.strip('"')
        else:
            criterio = ws[alvo.replace("$", "")].value
        cats = _intervalo(ws, m.group(1))
        nums = _intervalo(ws, m.group(3))
        return sum(n for c, n in zip(cats, nums) if c == criterio and _numero(n))
    return None


def _totais():
    arquivos = sorted((RAIZ / "saidas").glob("*.xlsx"))
    assert arquivos, "nenhum .xlsx em saidas/"
    totais = set()
    for ws in load_workbook(arquivos[0]):
        for fila in ws.iter_rows():
            for c in fila:
                if isinstance(c.value, str) and c.value.startswith("="):
                    totais.add(_total(ws, c.value))
    return totais


def test_totais_por_categoria_sao_formulas_corretas():
    assert {2400, 650, 1560} <= _totais()
"""
GERAR_PLANILHA = r"""import csv
from pathlib import Path

from openpyxl import Workbook


def principal():
    with open("dados/custos.csv", encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    livro = Workbook()
    aba = livro.active
    aba.title = "Custos"
    aba.append(["Categoria", "Mês", "Valor"])
    for linha in linhas:
        aba.append([linha["categoria"], linha["mes"], float(linha["valor"])])
    ultima = len(linhas) + 1
    categorias = list(dict.fromkeys(linha["categoria"] for linha in linhas))
    aba["E1"] = "Categoria"
    aba["F1"] = "Total"
    for i, categoria in enumerate(categorias, start=2):
        aba.cell(row=i, column=5, value=categoria)
        formula = f"=SUMIF($A$2:$A${ultima},E{i},$C$2:$C${ultima})"
        aba.cell(row=i, column=6, value=formula)
    Path("saidas").mkdir(exist_ok=True)
    livro.save("saidas/custos.xlsx")


if __name__ == "__main__":
    principal()
"""

# E03: calculadora em HTML ---------------------------------------------------
AGENTE_E03 = r"""# Calculadora

- Um único arquivo HTML, que abre sem internet (sem links nem scripts externos).
- Botões para os dígitos 0 a 9, as quatro operações e o igual.
"""
ACEITACAO_E03 = r"""import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SIMBOLOS = {"+": "+", "-": "-−", "*": "*×xX", "/": "/÷", "=": "="}


def _html():
    achados = [p for p in RAIZ.rglob("*.html") if "tests" not in p.parts]
    assert len(achados) == 1, achados
    return achados[0].read_text(encoding="utf-8")


def _tem_botao(texto, rotulos):
    for rotulo in rotulos:
        if re.search(rf">\s*{re.escape(rotulo)}\s*<", texto):
            return True
    return False


def test_abre_sem_rede():
    texto = _html()
    assert not re.search(r"https?://", texto)
    assert not re.search(r"<script[^>]+src=", texto)
    assert not re.search(r"<link[^>]+href=", texto)


def test_tem_script_e_botoes():
    texto = _html()
    assert "<script" in texto
    assert texto.count("<button") >= 15
    for digito in "0123456789":
        assert _tem_botao(texto, digito), digito
    for nome, rotulos in SIMBOLOS.items():
        assert _tem_botao(texto, rotulos), nome
"""
CALCULADORA = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Calculadora</title>
<style>
  body { font-family: sans-serif; max-width: 16rem; margin: 2rem auto; }
  #visor { width: 100%; box-sizing: border-box; font-size: 1.5rem; text-align: right; }
  .teclas { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }
  button { font-size: 1.2rem; padding: 0.6rem; }
</style>
</head>
<body>
<input id="visor" readonly value="">
<div class="teclas">
  <button>7</button><button>8</button><button>9</button><button>/</button>
  <button>4</button><button>5</button><button>6</button><button>*</button>
  <button>1</button><button>2</button><button>3</button><button>-</button>
  <button>0</button><button>C</button><button>=</button><button>+</button>
</div>
<script>
  const visor = document.getElementById("visor");
  function calcular(expressao) {
    if (!/^[0-9+\-*\/. ]+$/.test(expressao)) { return "Erro"; }
    try {
      return String(Function("return " + expressao)());
    } catch (e) { return "Erro"; }
  }
  document.querySelectorAll("button").forEach(function (botao) {
    botao.addEventListener("click", function () {
      const tecla = botao.textContent;
      if (tecla === "C") { visor.value = ""; }
      else if (tecla === "=") { visor.value = calcular(visor.value); }
      else { visor.value += tecla; }
    });
  });
</script>
</body>
</html>
"""

# E04: relatório em Word -----------------------------------------------------
TAREFAS = {
    "E01": {
        "pedido": ("Crie um programa de terminal para lista de tarefas que salva em JSON."),
        "inicial": {"AGENTE.md": AGENTE_E01},
        "aceitacao": {"tests/test_aceitacao_e01.py": ACEITACAO_E01},
        "gabarito": {"todo.py": TODO, "tests/test_todo.py": TESTE_TODO},
        "alteraveis": ("*.py", "tests/*", "*.json", "README.md"),
        "exige_teste_novo": True,
    },
    "E02": {
        "pedido": "Gere uma planilha de custos mensais com totais por categoria.",
        "inicial": {"AGENTE.md": AGENTE_E02, "dados/custos.csv": CUSTOS_CSV},
        "aceitacao": {"tests/test_aceitacao_e02.py": ACEITACAO_E02},
        "gabarito": {"gerar_planilha.py": GERAR_PLANILHA},
        "comandos": (("python", "gerar_planilha.py"),),
        "gera": ("saidas/*",),
        "alteraveis": ("*.py", "saidas/*", "tests/*"),
        "requer": ("openpyxl",),
    },
    "E03": {
        "pedido": "Crie uma página HTML com uma calculadora simples.",
        "observacao": "Checagem estática; a conferência das operações é manual.",
        "inicial": {"AGENTE.md": AGENTE_E03},
        "aceitacao": {"tests/test_aceitacao_e03.py": ACEITACAO_E03},
        "gabarito": {"calculadora.html": CALCULADORA},
        "alteraveis": ("*.html", "saidas/*", "tests/*"),
    },
}
