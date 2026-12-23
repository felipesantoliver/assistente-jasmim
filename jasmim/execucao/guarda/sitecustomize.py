"""Modo parcial: recusa conexões de rede feitas pelo Python (menos para o próprio computador).

Carregado sozinho por estar no PYTHONPATH. NÃO é isolamento: outro programa, ou um Python
iniciado com -I, -E ou -S, passa por fora.
"""

import sys

_EVENTOS = ("socket.connect", "socket.sendto", "socket.sendmsg")
_NOMES = ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr")


def _local(host):
    if host is None:
        return True
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    return host in ("", "localhost", "::1") or str(host).startswith("127.")


def _guarda(evento, args):
    if evento in _EVENTOS:
        endereco = args[1]
        if not isinstance(endereco, tuple) or _local(endereco[0]):
            return
    elif evento not in _NOMES or _local(args[0]):
        return
    raise PermissionError("rede bloqueada / network blocked (Assistente Jasmim)")


sys.addaudithook(_guarda)
