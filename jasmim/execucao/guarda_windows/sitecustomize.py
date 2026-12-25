"""AppContainer: em algumas versões do Windows o acesso a `nul` é negado, e o pytest o abre.

O isolador copia este arquivo para o TEMP da execução e o carrega pelo PYTHONPATH. Só troca
`os.devnull` por um arquivo desse TEMP quando o `nul` é mesmo negado.
"""

import os

try:
    os.close(os.open(os.devnull, os.O_RDWR))
except PermissionError:
    os.devnull = os.path.join(os.environ["TEMP"], "devnull")
    open(os.devnull, "ab").close()
