"""Chamadas do Windows por ctypes: Job Object, perfil de AppContainer e CreateProcessW.

Só é importado no Windows. Todas as funções têm argtypes e restype declarados, porque em
64 bits um HANDLE tratado como int é truncado.
"""

from __future__ import annotations

import ctypes
import subprocess
from ctypes import POINTER, byref, c_size_t, c_void_p
from ctypes import wintypes as w

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
userenv = ctypes.WinDLL("userenv", use_last_error=True)


class BASIC_LIMIT(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", w.DWORD),
        ("MinimumWorkingSetSize", c_size_t),
        ("MaximumWorkingSetSize", c_size_t),
        ("ActiveProcessLimit", w.DWORD),
        ("Affinity", c_size_t),
        ("PriorityClass", w.DWORD),
        ("SchedulingClass", w.DWORD),
    ]


class EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", BASIC_LIMIT),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", c_size_t),
        ("JobMemoryLimit", c_size_t),
        ("PeakProcessMemoryUsed", c_size_t),
        ("PeakJobMemoryUsed", c_size_t),
    ]


class STARTUPINFO(ctypes.Structure):
    _fields_ = [
        ("cb", w.DWORD),
        ("lpReserved", w.LPWSTR),
        ("lpDesktop", w.LPWSTR),
        ("lpTitle", w.LPWSTR),
        ("dwX", w.DWORD),
        ("dwY", w.DWORD),
        ("dwXSize", w.DWORD),
        ("dwYSize", w.DWORD),
        ("dwXCountChars", w.DWORD),
        ("dwYCountChars", w.DWORD),
        ("dwFillAttribute", w.DWORD),
        ("dwFlags", w.DWORD),
        ("wShowWindow", w.WORD),
        ("cbReserved2", w.WORD),
        ("lpReserved2", c_void_p),
        ("hStdInput", w.HANDLE),
        ("hStdOutput", w.HANDLE),
        ("hStdError", w.HANDLE),
    ]


class STARTUPINFOEX(ctypes.Structure):
    _fields_ = [("StartupInfo", STARTUPINFO), ("lpAttributeList", c_void_p)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", w.HANDLE),
        ("hThread", w.HANDLE),
        ("dwProcessId", w.DWORD),
        ("dwThreadId", w.DWORD),
    ]


class SECURITY_CAPABILITIES(ctypes.Structure):
    _fields_ = [
        ("AppContainerSid", c_void_p),
        ("Capabilities", c_void_p),
        ("CapabilityCount", w.DWORD),
        ("Reserved", w.DWORD),
    ]


def _declarar(dll, nome, restype, *argtypes):
    funcao = getattr(dll, nome)
    funcao.restype = restype
    funcao.argtypes = list(argtypes)
    return funcao


_CreateJob = _declarar(kernel32, "CreateJobObjectW", w.HANDLE, c_void_p, w.LPCWSTR)
_SetJob = _declarar(
    kernel32, "SetInformationJobObject", w.BOOL, w.HANDLE, ctypes.c_int, c_void_p, w.DWORD
)
_AssignJob = _declarar(kernel32, "AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)
_TerminateJob = _declarar(kernel32, "TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)
_Close = _declarar(kernel32, "CloseHandle", w.BOOL, w.HANDLE)
_SetHandle = _declarar(kernel32, "SetHandleInformation", w.BOOL, w.HANDLE, w.DWORD, w.DWORD)
_InitAttr = _declarar(
    kernel32,
    "InitializeProcThreadAttributeList",
    w.BOOL,
    c_void_p,
    w.DWORD,
    w.DWORD,
    POINTER(c_size_t),
)
_UpdateAttr = _declarar(
    kernel32,
    "UpdateProcThreadAttribute",
    w.BOOL,
    c_void_p,
    w.DWORD,
    c_size_t,
    c_void_p,
    c_size_t,
    c_void_p,
    c_void_p,
)
_DeleteAttr = _declarar(kernel32, "DeleteProcThreadAttributeList", None, c_void_p)
_CreateProcess = _declarar(
    kernel32,
    "CreateProcessW",
    w.BOOL,
    w.LPCWSTR,
    w.LPWSTR,
    c_void_p,
    c_void_p,
    w.BOOL,
    w.DWORD,
    c_void_p,
    w.LPCWSTR,
    c_void_p,
    POINTER(PROCESS_INFORMATION),
)
_Resume = _declarar(kernel32, "ResumeThread", w.DWORD, w.HANDLE)
_Wait = _declarar(kernel32, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)
_ExitCode = _declarar(kernel32, "GetExitCodeProcess", w.BOOL, w.HANDLE, POINTER(w.DWORD))
_Terminate = _declarar(kernel32, "TerminateProcess", w.BOOL, w.HANDLE, w.UINT)
_LocalFree = _declarar(kernel32, "LocalFree", c_void_p, c_void_p)
_SidToString = _declarar(advapi32, "ConvertSidToStringSidW", w.BOOL, c_void_p, POINTER(c_void_p))


def _erro(funcao: str) -> OSError:
    codigo = ctypes.get_last_error()
    return OSError(f"{funcao}: erro {codigo} ({ctypes.FormatError(codigo).strip()})")


class Job:
    """Limite de memória por processo e no total; fechar o Job mata todos os processos."""

    def __init__(self, memoria_mib: int) -> None:
        self.handle = _CreateJob(None, None)
        if not self.handle:
            raise _erro("CreateJobObjectW")
        limites = EXTENDED_LIMIT()
        # memória por processo (0x100), do job (0x200), matar ao fechar (0x2000)
        limites.BasicLimitInformation.LimitFlags = 0x100 | 0x200 | 0x2000
        limites.ProcessMemoryLimit = limites.JobMemoryLimit = memoria_mib << 20
        if not _SetJob(self.handle, 9, byref(limites), ctypes.sizeof(limites)):
            erro = _erro("SetInformationJobObject")
            self.fechar()
            raise erro

    def incluir(self, processo: int) -> None:
        if not _AssignJob(self.handle, processo):
            raise _erro("AssignProcessToJobObject")

    def matar(self) -> None:
        if self.handle:
            _TerminateJob(self.handle, 1)

    def fechar(self) -> None:
        if self.handle:
            _Close(self.handle)
            self.handle = None


def perfil_appcontainer(nome: str) -> tuple[c_void_p, str]:
    """(SID, SID em texto). Cria o perfil do usuário se ainda não existir."""
    criar = _declarar(
        userenv,
        "CreateAppContainerProfile",
        ctypes.c_long,
        w.LPCWSTR,
        w.LPCWSTR,
        w.LPCWSTR,
        c_void_p,
        w.DWORD,
        POINTER(c_void_p),
    )
    derivar = _declarar(
        userenv,
        "DeriveAppContainerSidFromAppContainerName",
        ctypes.c_long,
        w.LPCWSTR,
        POINTER(c_void_p),
    )
    sid = c_void_p()
    hr = criar(nome, nome, "Assistente Jasmim: executor sem rede", None, 0, byref(sid))
    if hr & 0xFFFFFFFF == 0x800700B7:  # já existe
        hr = derivar(nome, byref(sid))
    if hr != 0:
        raise OSError(f"AppContainer: HRESULT 0x{hr & 0xFFFFFFFF:08X}")
    texto = c_void_p()
    if not _SidToString(sid, byref(texto)):
        raise _erro("ConvertSidToStringSidW")
    try:
        return sid, ctypes.wstring_at(texto)
    finally:
        _LocalFree(texto)


class ProcessoAppContainer:
    """Processo criado suspenso dentro do AppContainer, posto no Job e só então liberado."""

    def __init__(
        self,
        argv: list[str],
        *,
        cwd: str,
        ambiente: dict[str, str],
        handles: tuple[int, int, int],  # entrada, saída, erros
        sid: c_void_p,
        memoria_mib: int,
    ) -> None:
        for handle in handles:
            if not _SetHandle(handle, 1, 1):  # HANDLE_FLAG_INHERIT
                raise _erro("SetHandleInformation")
        tamanho = c_size_t()
        _InitAttr(None, 2, 0, byref(tamanho))
        atributos = ctypes.create_string_buffer(tamanho.value)
        if not _InitAttr(atributos, 2, 0, byref(tamanho)):
            raise _erro("InitializeProcThreadAttributeList")
        capacidades = SECURITY_CAPABILITIES(sid, None, 0, 0)  # nenhuma capacidade: sem rede
        herdados = (w.HANDLE * 3)(*handles)
        info = PROCESS_INFORMATION()
        self._job = Job(memoria_mib)
        try:
            for chave, valor in ((0x20009, capacidades), (0x20002, herdados)):
                if not _UpdateAttr(
                    atributos, 0, chave, byref(valor), ctypes.sizeof(valor), None, None
                ):
                    raise _erro("UpdateProcThreadAttribute")
            inicio = STARTUPINFOEX()
            inicio.StartupInfo.cb = ctypes.sizeof(inicio)
            inicio.StartupInfo.dwFlags = 0x100  # STARTF_USESTDHANDLES
            si = inicio.StartupInfo
            si.hStdInput, si.hStdOutput, si.hStdError = handles
            inicio.lpAttributeList = ctypes.addressof(atributos)
            linha = ctypes.create_unicode_buffer(subprocess.list2cmdline(argv))
            bloco = "".join(f"{k}={v}\0" for k, v in sorted(ambiente.items(), key=_chave))
            env = ctypes.create_unicode_buffer(bloco)
            # lista de atributos, ambiente Unicode, suspenso, sem janela
            opcoes = 0x80000 | 0x400 | 0x4 | 0x08000000
            if not _CreateProcess(
                None, linha, None, None, True, opcoes, env, cwd, byref(inicio), byref(info)
            ):
                raise _erro("CreateProcessW")
        except OSError:
            self._job.fechar()
            raise
        finally:
            _DeleteAttr(atributos)
        self._handle, self.pid = info.hProcess, info.dwProcessId
        try:
            self._job.incluir(info.hProcess)
            if _Resume(info.hThread) == 0xFFFFFFFF:
                raise _erro("ResumeThread")
        except OSError:
            _Terminate(info.hProcess, 1)
            _Close(info.hProcess)
            self._job.fechar()
            raise
        finally:
            _Close(info.hThread)

    def poll(self) -> int | None:
        if self._handle is None or _Wait(self._handle, 0) != 0:
            return None
        codigo = w.DWORD()
        _ExitCode(self._handle, byref(codigo))
        return codigo.value

    def matar(self) -> None:
        self._job.matar()

    def fechar(self) -> None:
        if self._handle is not None:
            self._job.matar()
            _Wait(self._handle, 10_000)
            _Close(self._handle)
            self._handle = None
            self._job.fechar()


def _chave(item: tuple[str, str]) -> str:
    return item[0].upper()
