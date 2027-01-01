"""Windows: AppContainer sem capacidade de rede, com Job Object.

O AppContainer só enxerga o que libera o SID do pacote. O `icacls` dá leitura às pastas do
Python (permissão que fica) e escrita à pasta do projeto (retirada ao fim de cada execução,
porque um SID de pacote deixado numa pasta pode atrapalhar outros programas isolados).
Onde o AppContainer nega o dispositivo NUL, `guarda_nul` dá um substituto ao Python.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from jasmim.execucao.isolador import Isolador, Processo, pastas_do_python

NOME_PERFIL = "AssistenteJasmim.Executor"
GUARDA_NUL = Path(__file__).with_name("guarda_nul") / "sitecustomize.py"


def _icacls(*args: str) -> subprocess.CompletedProcess:
    exe = os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"), "System32", "icacls.exe")
    return subprocess.run(  # noqa: S603 - caminho fixo do Windows
        [exe, *args, "/Q"], capture_output=True, timeout=300, creationflags=0x08000000
    )


class _ProcessoComPermissao:
    def __init__(self, processo, revogar) -> None:
        self._processo, self._revogar = processo, revogar
        self.pid = processo.pid

    def poll(self) -> int | None:
        return self._processo.poll()

    def matar(self) -> None:
        self._processo.matar()

    def fechar(self) -> None:
        try:
            self._processo.fechar()
        finally:
            self._revogar()


class IsoladorAppContainer(Isolador):
    nome = "appcontainer"

    def __init__(self) -> None:
        from jasmim.execucao import win_api

        self._api = win_api
        self._sid, self.sid_texto = win_api.perfil_appcontainer(NOME_PERFIL)
        self.pastas_liberadas: set[Path] = set()  # leitura que permanece

    def _liberar_python(self, python: str) -> None:
        for pasta in pastas_do_python(python):
            if pasta not in self.pastas_liberadas:
                # em "Arquivos de Programas" falha sem administrador, mas já é legível
                _icacls(str(pasta), "/grant", f"*{self.sid_texto}:(OI)(CI)(RX)")
                self.pastas_liberadas.add(pasta)

    def _liberar_pai(self, projeto: Path) -> None:
        """Só atributos da pasta acima, sem herança: o pytest a consulta ao coletar."""
        if projeto.parent not in self.pastas_liberadas:
            _icacls(str(projeto.parent), "/grant", f"*{self.sid_texto}:(RA,REA,RC,S,X)")

    def _revogar(self, projeto: Path) -> None:
        _icacls(str(projeto), "/remove:g", f"*{self.sid_texto}")
        if projeto.parent not in self.pastas_liberadas:
            _icacls(str(projeto.parent), "/remove:g", f"*{self.sid_texto}")

    def iniciar(self, argv, *, projeto, python, ambiente, saida, erros, limites) -> Processo:
        import msvcrt

        self._liberar_python(python)
        feito = _icacls(str(projeto), "/grant", f"*{self.sid_texto}:(OI)(CI)(M)")
        if feito.returncode != 0:
            raise OSError(f"icacls falhou ({feito.returncode}) em {projeto}")
        self._liberar_pai(projeto)
        try:
            # a pasta temporária fica dentro do projeto, que o AppContainer lê
            shutil.copyfile(GUARDA_NUL, Path(ambiente["TEMP"]) / "sitecustomize.py")
            ambiente = {**ambiente, "PYTHONPATH": ambiente["TEMP"]}
            with open(os.devnull, "rb") as nulo:
                entrada, padrao, falhas = (
                    msvcrt.get_osfhandle(a.fileno()) for a in (nulo, saida, erros)
                )
                processo = self._api.ProcessoAppContainer(
                    argv,
                    cwd=str(projeto),
                    ambiente=ambiente,
                    handles=(entrada, padrao, falhas),
                    sid=self._sid,
                    memoria_mib=limites.memoria_mib,
                )
        except OSError:
            self._revogar(projeto)
            raise
        return _ProcessoComPermissao(processo, lambda: self._revogar(projeto))
