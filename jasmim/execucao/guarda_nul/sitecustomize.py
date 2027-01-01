"""AppContainer: em algumas versões do Windows (Server) abrir o dispositivo NUL é negado.

Carregado sozinho por estar no PYTHONPATH do processo isolado. Só age quando o NUL
não abre: aí `os.devnull` passa a apontar para um arquivo da pasta temporária da
execução, que é apagada no fim. O pytest abre `os.devnull` na captura e no log.
"""

import os


def _ajustar() -> None:
    try:
        with open(os.devnull, "r+b"):
            return
    except OSError:
        pass
    substituto = os.path.join(os.environ["TEMP"], "nul-substituto")
    with open(substituto, "ab"):
        pass
    os.devnull = substituto


_ajustar()
