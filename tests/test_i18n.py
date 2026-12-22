import re
import string
from pathlib import Path

import pytest

from jasmim import i18n
from jasmim.i18n import en, pt

RAIZ = Path(__file__).resolve().parents[1] / "jasmim"


def _campos(texto):
    return {nome for _, nome, _, _ in string.Formatter().parse(texto) if nome}


def test_mesmas_chaves_nos_dois_idiomas():
    assert set(pt.TEXTOS) == set(en.TEXTOS)


def test_mesmos_parametros_nos_dois_idiomas():
    for chave in pt.TEXTOS:
        assert _campos(pt.TEXTOS[chave]) == _campos(en.TEXTOS[chave]), chave


def test_chaves_usadas_no_codigo_existem():
    usadas = set()
    for arquivo in RAIZ.rglob("*.py"):
        if "i18n" in arquivo.parts:
            continue
        texto = arquivo.read_text(encoding="utf-8")
        usadas |= set(re.findall(r'\bt\(\s*"([a-z_.]+)"', texto))
        usadas |= set(re.findall(r'_progresso\([^,]+,\s*"([a-z_.]+)"', texto))
        usadas |= set(re.findall(r'"chave":\s*"([a-z_.]+)"', texto))
        usadas |= {f"cli.ajuda.{x}" for x in re.findall(r't\("cli\.ajuda\.([a-z_]+)"', texto)}
    faltando = usadas - set(pt.TEXTOS)
    assert not faltando, faltando


def test_codigos_de_erro_de_download_tem_texto():
    texto = (RAIZ / "servidor" / "download.py").read_text(encoding="utf-8")
    texto += (RAIZ / "servidor" / "binario.py").read_text(encoding="utf-8")
    codigos = set(re.findall(r'(?:ErroDownload|__init__)\(\s*"([a-z_]+)"', texto))
    assert codigos
    assert {f"erro.{c}" for c in codigos} <= set(pt.TEXTOS)


def test_t_troca_idioma_e_cai_para_a_chave():
    i18n.definir_idioma("en")
    assert i18n.t("sobre.licenca") == "App license: MIT"
    assert i18n.t("chave.inexistente") == "chave.inexistente"
    with pytest.raises(ValueError):
        i18n.definir_idioma("fr")
