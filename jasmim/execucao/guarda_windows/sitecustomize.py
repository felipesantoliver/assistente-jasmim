"""Ajustes para o Python rodar dentro do AppContainer.

O isolador copia este arquivo para o temporário da execução e o carrega pelo PYTHONPATH.

1. O Windows troca TEMP e TMP do AppContainer por uma pasta própria, que dura entre execuções:
   uma tarefa veria as sobras da outra. TEMP e TMP voltam para a pasta deste arquivo, que é
   apagada ao fim da execução.
2. Em algumas versões do Windows o acesso a `nul` é negado, e o pytest o abre. Só então
   `os.devnull` vira um arquivo desse TEMP.
3. Desde o Python 3.12.4, `os.mkdir(pasta, 0o700)` no Windows cria uma ACL que não inclui o
   SID do pacote: o processo cria a pasta e não consegue usá-la (`tmp_path` do pytest,
   `tempfile.mkdtemp`). Aqui a pasta passa a herdar a permissão da pasta acima.
"""

import os

os.environ["TEMP"] = os.environ["TMP"] = os.path.dirname(os.path.abspath(__file__))

try:
    os.close(os.open(os.devnull, os.O_RDWR))
except PermissionError:
    os.devnull = os.path.join(os.environ["TEMP"], "devnull")
    open(os.devnull, "ab").close()

_mkdir = os.mkdir


def _mkdir_herdando(path, mode=0o777, *, dir_fd=None):
    _mkdir(path, 0o777 if mode == 0o700 else mode, dir_fd=dir_fd)


os.mkdir = _mkdir_herdando
