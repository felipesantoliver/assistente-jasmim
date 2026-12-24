"""Guardas do repositório: prompts nos dois idiomas, tamanho dos arquivos, estado curto."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LIMITE_LINHAS = 340  # arquivos pequenos cabem inteiros numa resposta (e no editor web)


def test_prompts_existem_nos_dois_idiomas_com_as_mesmas_variaveis():
    pt = {p.name for p in (RAIZ / "prompts" / "pt").glob("*.md")}
    en = {p.name for p in (RAIZ / "prompts" / "en").glob("*.md")}
    assert pt == en
    assert {"sistema.md", "agente.md", "conversa.md"} <= pt
    for nome in pt:
        a = (RAIZ / "prompts" / "pt" / nome).read_text(encoding="utf-8")
        b = (RAIZ / "prompts" / "en" / nome).read_text(encoding="utf-8")
        assert set(re.findall(r"\{\{(\w+)\}\}", a)) == set(re.findall(r"\{\{(\w+)\}\}", b)), nome
    sistema = (RAIZ / "prompts" / "pt" / "sistema.md").read_text(encoding="utf-8")
    for variavel in ("{{nome_assistente}}", "{{nome_usuario}}", "{{modelo_nome}}"):
        assert variavel in sistema


def test_arquivos_python_nao_passam_do_limite():
    longos = {}
    for pasta in ("jasmim", "tests"):
        for arquivo in (RAIZ / pasta).rglob("*.py"):
            linhas = len(arquivo.read_text(encoding="utf-8").splitlines())
            if linhas > LIMITE_LINHAS:
                longos[str(arquivo.relative_to(RAIZ))] = linhas
    assert not longos, longos


def test_estado_tem_no_maximo_40_linhas():
    estado = RAIZ / "docs" / "ESTADO.md"
    if estado.exists():
        assert len(estado.read_text(encoding="utf-8").splitlines()) <= 40
