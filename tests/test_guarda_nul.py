"""O substituto do NUL usado no AppContainer.

A negação é simulada apontando `os.devnull` para uma pasta, que não abre como arquivo.
"""

import os
import subprocess
import sys
from pathlib import Path

GUARDA = Path(__file__).parents[1] / "jasmim" / "execucao" / "guarda_nul" / "sitecustomize.py"


def _pytest_com_nul_negado(tmp_path, com_guarda):
    projeto, temporario = tmp_path / "projeto", tmp_path / "temp"
    projeto.mkdir()
    temporario.mkdir()
    (projeto / "test_a.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    guarda = f"runpy.run_path({str(GUARDA)!r})\n" if com_guarda else ""
    script = (
        "import os, runpy, sys\n"
        f"os.devnull = {str(temporario)!r}\n"
        f"{guarda}"
        "import pytest\n"
        "sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--rootdir=.']))\n"
    )
    ambiente = {**os.environ, "TEMP": str(temporario)}
    ambiente.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=projeto,
        env=ambiente,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=120,
    )


def test_sem_a_guarda_o_pytest_nem_comeca(tmp_path):
    assert _pytest_com_nul_negado(tmp_path, com_guarda=False).returncode != 0


def test_com_a_guarda_o_pytest_roda(tmp_path):
    r = _pytest_com_nul_negado(tmp_path, com_guarda=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_nao_mexe_no_devnull_quando_ele_abre(tmp_path):
    script = f"import os, runpy\nrunpy.run_path({str(GUARDA)!r})\nprint(os.devnull)\n"
    r = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=60, check=True
    )
    assert r.stdout.strip() == os.devnull
