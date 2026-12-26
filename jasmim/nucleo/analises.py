"""Análises da verificação que não executam nada: sintaxe, nomes e leitura das saídas."""

from __future__ import annotations

import io
import json
import re
import tomllib
import warnings
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

from jasmim.i18n import t
from jasmim.indice import Indice, simbolos

MAX_RELACIONADOS = 30
# a parte que todo arquivo Office de verdade tem, por extensão
_OFFICE = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml"}


def _formato_errado(dados: bytes, parte: str) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(dados)) as arquivo:
            return parte not in arquivo.namelist()
    except zipfile.BadZipFile:
        return True


def _erro_de_sintaxe(relativo: str, dados: bytes) -> str:
    """'' se está certo. `compile` analisa sem executar."""
    sufixo = PurePosixPath(relativo).suffix.lower()
    try:
        if sufixo in (".py", ".pyw"):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                compile(dados, relativo, "exec", dont_inherit=True)
        elif sufixo == ".json":
            json.loads(dados.decode("utf-8-sig"))
        elif sufixo == ".toml":
            tomllib.loads(dados.decode("utf-8-sig"))
        elif sufixo in _OFFICE and _formato_errado(dados, _OFFICE[sufixo]):
            return t(f"verif.nao_e_{sufixo[1:]}", caminho=relativo)
    except SyntaxError as erro:
        return f"{relativo}:{erro.lineno}: {erro.msg}"
    except (ValueError, RecursionError) as erro:
        return f"{relativo}: {erro}"[:300]
    return ""


def sintaxe(projeto: Path, arquivos: list[str], antes) -> list[str]:
    """Erros novos: o que já estava quebrado antes da tarefa não conta."""
    erros = []
    for relativo in arquivos:
        caminho = projeto / relativo
        if not caminho.is_file():
            continue
        erro = _erro_de_sintaxe(relativo, caminho.read_bytes())
        anterior = antes(relativo)
        if erro and (anterior is None or not _erro_de_sintaxe(relativo, anterior)):
            erros.append(erro)
    return erros


def _extrair(dados: bytes | None):
    if dados is None:
        return None
    try:
        return simbolos.extrair(dados.decode("utf-8-sig"))
    except UnicodeError:
        return None


def nomes(projeto: Path, arquivos: list[str], antes) -> tuple[set[str], set[str]]:
    """(nomes definidos antes ou depois nos arquivos mudados, nomes de topo que sumiram)."""
    todos: set[str] = set()
    removidos: set[str] = set()
    for relativo in arquivos:
        if not relativo.endswith(".py"):
            continue
        caminho = projeto / relativo
        velho = _extrair(antes(relativo))
        novo = _extrair(caminho.read_bytes() if caminho.is_file() else None)
        for extraido in (velho, novo):
            todos |= {s.nome for s in extraido[0]} if extraido else set()
        if velho and (novo or not caminho.is_file()):
            topo = {s.nome for s in velho[0] if s.qualificado == s.nome}
            removidos |= topo - ({s.nome for s in novo[0]} if novo else set())
    return todos, removidos


def eh_teste(relativo: str) -> bool:
    nome = PurePosixPath(relativo).name
    return nome.endswith(".py") and (nome.startswith("test_") or nome.endswith("_test.py"))


def relacionados(
    indice: Indice, testes: list[str], arquivos: list[str], definidos: set[str]
) -> list[str]:
    """Testes que mudaram, têm o nome do módulo ou usam algo definido nos arquivos mudados."""
    modulos = {PurePosixPath(a).stem for a in arquivos if a.endswith(".py")}
    achados = {t for t in testes if t in arquivos}
    achados |= {t for t in testes if PurePosixPath(t).stem.removeprefix("test_") in modulos}
    indice.atualizar()
    for nome in sorted({n for n in definidos | modulos if not n.startswith("__")}):
        achados |= {c for c, *_ in indice.buscar_referencias(nome, 80) if c in testes}
    return sorted(achados)[:MAX_RELACIONADOS]


# O ruff 0.17 liga centenas de regras por padrão, inclusive de estilo, que reprovariam código
# que funciona. Projeto sem configuração própria é conferido só por erros (E4, E7, E9 e F).
SO_ERROS = ("--isolated", "--select", "E4,E7,E9,F")


def opcoes_ruff(projeto: Path) -> tuple[str, ...]:
    """() se o projeto configura o ruff; senão as opções que restringem a erros."""
    if any((projeto / nome).is_file() for nome in ("ruff.toml", ".ruff.toml")):
        return ()
    try:
        texto = (projeto / "pyproject.toml").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return SO_ERROS
    return () if "[tool.ruff" in texto else SO_ERROS


_RUFF = re.compile(r"^(?P<arquivo>.+?):\d+:\d+: (?P<resto>.+)$", re.MULTILINE)
_PYTEST = re.compile(r"^(?:FAILED|ERROR) (.+?)(?: - .*)?$", re.MULTILINE)


def falhas_ruff(saida: str) -> Counter:
    """Sem linha e coluna, que mudam quando o arquivo é editado."""
    return Counter(f"{m['arquivo']}: {m['resto']}" for m in _RUFF.finditer(saida))


def falhas_pytest(saida: str, codigo: int) -> Counter:
    if codigo in (0, 5):  # 5: nenhum teste coletado
        return Counter()
    return Counter(_PYTEST.findall(saida)) or Counter([f"pytest saiu com código {codigo}"])


def sem_resultado(saida: str, codigo: int) -> bool:
    """Saiu com erro sem apontar nenhum teste."""
    return codigo not in (0, 5) and not _PYTEST.search(saida)


def resumir_pytest(saida: str) -> str:
    """As linhas com a causa (`E ...`) e o local da falha, que é o que orienta o conserto."""
    uteis = [
        linha
        for linha in saida.split("\n")
        if linha.startswith(("E ", "> ")) or re.match(r"^\S+\.py:\d+:", linha)
    ]
    return "\n".join(uteis[:30]) or saida[-800:]
