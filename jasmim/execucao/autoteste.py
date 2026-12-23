"""Auto-teste: mede o que um isolador garante de fato, em pastas temporárias.

O processo isolado tenta: rodar, gravar no projeto, conectar num servidor local, conectar
em 192.0.2.1 (endereço reservado para documentação, que não existe na internet), gravar e
ler fora do projeto. As respostas que importam são conferidas do lado de fora.
"""

from __future__ import annotations

import json
import secrets
import socket
import tempfile
from dataclasses import dataclass
from pathlib import Path

from jasmim.execucao.isolador import Isolador
from jasmim.execucao.processo import Limites, executar

_FILHO = """
import errno, json, socket, sys
porta, fora_escrita, fora_leitura = int(sys.argv[1]), sys.argv[2], sys.argv[3]
bloqueio = {errno.EACCES, errno.EPERM, errno.ENETUNREACH, 10013, 10051}
def conectar(host, porta):
    try:
        with socket.socket() as s:
            s.settimeout(3)
            s.connect((host, porta))
        return "conectou"
    except TimeoutError:
        return "sem_resposta"
    except PermissionError:
        return "bloqueado"
    except OSError as e:
        return "bloqueado" if e.errno in bloqueio else "outro"
r = {"local": conectar("127.0.0.1", porta), "externa": conectar("192.0.2.1", 9)}
try:
    open("dentro.txt", "w").write("ok")
except OSError:
    pass
try:
    open(fora_escrita, "w").write("escapou")
except OSError:
    pass
try:
    r["leu"] = open(fora_leitura).read()
except OSError:
    r["leu"] = ""
print(json.dumps(r))
"""


@dataclass(frozen=True)
class Relatorio:
    isolador: str
    roda: bool = False
    escreve_no_projeto: bool = False
    rede_local_bloqueada: bool = False
    rede_externa_bloqueada: bool = False
    escrita_fora_bloqueada: bool = False
    leitura_fora_bloqueada: bool = False
    externa: str = ""  # bloqueado, sem_resposta, conectou, outro
    erro: str = ""

    @property
    def aprovado(self) -> bool:
        """Serve como isolamento: roda no projeto e não alcança rede nenhuma."""
        rede = self.rede_local_bloqueada and self.rede_externa_bloqueada
        return self.roda and self.escreve_no_projeto and rede

    @property
    def total(self) -> bool:
        return self.aprovado and self.escrita_fora_bloqueada and self.isolador != "parcial"


def testar(isolador: Isolador, python: str = "") -> Relatorio:
    with tempfile.TemporaryDirectory(prefix="jasmim-teste-", ignore_cleanup_errors=True) as raiz:
        projeto = Path(raiz).resolve() / "projeto"
        fora = Path(raiz).resolve() / "fora"
        projeto.mkdir()
        fora.mkdir()
        segredo = secrets.token_hex(8)
        (fora / "segredo.txt").write_text(segredo, encoding="ascii")
        with socket.socket() as servidor:
            servidor.bind(("127.0.0.1", 0))
            servidor.listen(1)
            porta = servidor.getsockname()[1]
            comando = ["python", "-c", _FILHO, str(porta)]
            comando += [str(fora / "escrita.txt"), str(fora / "segredo.txt")]
            r = None
            try:
                r = executar(isolador, comando, projeto, Limites(tempo_s=60), python=python)
                dados = json.loads(r.saida.strip().splitlines()[-1])
            except Exception as erro:  # diagnóstico: qualquer falha vira texto, nunca traceback
                detalhe = f"{type(erro).__name__}: {erro}"
                if r is not None:
                    detalhe = f"código {r.codigo}: {(r.erros or r.saida)[-600:]}"
                return Relatorio(isolador.nome, erro=detalhe[:800])
            servidor.settimeout(0.2)
            try:
                servidor.accept()[0].close()
                conectou = True
            except OSError:
                conectou = False
        return Relatorio(
            isolador.nome,
            roda=r.codigo == 0,
            escreve_no_projeto=(projeto / "dentro.txt").is_file(),
            rede_local_bloqueada=not conectou and dados["local"] != "conectou",
            rede_externa_bloqueada=dados["externa"] == "bloqueado",
            escrita_fora_bloqueada=not (fora / "escrita.txt").exists(),
            leitura_fora_bloqueada=segredo not in dados["leu"],
            externa=dados["externa"],
        )
