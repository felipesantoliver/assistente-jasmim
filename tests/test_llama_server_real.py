"""Confere o llama-server oficial de verdade. Só roda com JASMIM_TESTE_REAL=1.

Aponte JASMIM_LLAMA_SERVER para o executável (ex.: o que `jasmim servidor instalar` baixou).
Serve para pegar, ao trocar a tag fixada, uma flag que mudou de nome.
"""

import os
import subprocess

import pytest

pytestmark = [
    pytest.mark.real,
    pytest.mark.skipif(
        os.environ.get("JASMIM_TESTE_REAL") != "1", reason="defina JASMIM_TESTE_REAL=1"
    ),
]

FLAGS_USADAS = ["-m", "-c", "-ngl", "--host", "--port", "-np", "--no-webui", "-lv"]
FLAGS_USADAS += ["--cache-ram", "--ctx-checkpoints", "--cors-origins"]


@pytest.mark.skipif("JASMIM_LLAMA_SERVER" not in os.environ, reason="defina JASMIM_LLAMA_SERVER")
def test_flags_que_o_gerenciador_usa_existem():
    exe = os.environ["JASMIM_LLAMA_SERVER"]
    ajuda = subprocess.run([exe, "--help"], capture_output=True, text=True, timeout=60)
    texto = ajuda.stdout + ajuda.stderr
    for flag in FLAGS_USADAS:
        assert flag in texto, flag
