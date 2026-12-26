"""Um perfil Azure opcional por usuário local do Windows e caminho de diário."""
import os
import re
from secrets import token_hex
from threading import RLock

from .azure import Configuracao
from ..util import bytes_json, exigir, ler, sha

_GENERICA = 1
_PERSISTIR_NESTE_PC = 2
_NAO_ENCONTRADA = 1168
_LIMITE = 2560
_ERRO = "O Gerenciador de Credenciais do Windows está indisponível. Use a configuração temporária."
_MUDOU = "O perfil salvo mudou. Recarregue o painel e confira o destino novamente."
_TRAVA = RLock()


class _Windows:
    """Usa as funções Unicode de WinCred. Nunca enumera outras credenciais."""

    def __init__(self):
        import ctypes as c
        from ctypes.wintypes import BOOL, DWORD, FILETIME, LPWSTR

        class Credencial(c.Structure):
            _fields_ = [
                ("Flags", DWORD), ("Type", DWORD), ("TargetName", LPWSTR),
                ("Comment", LPWSTR), ("LastWritten", FILETIME),
                ("CredentialBlobSize", DWORD), ("CredentialBlob", c.c_void_p),
                ("Persist", DWORD), ("AttributeCount", DWORD), ("Attributes", c.c_void_p),
                ("TargetAlias", LPWSTR), ("UserName", LPWSTR),
            ]

        self.tipo = Credencial
        self.api = c.WinDLL("Advapi32.dll", use_last_error=True)
        ponteiro = c.POINTER(Credencial)
        self.api.CredReadW.argtypes = (LPWSTR, DWORD, DWORD, c.POINTER(ponteiro))
        self.api.CredReadW.restype = BOOL
        self.api.CredWriteW.argtypes = (ponteiro, DWORD)
        self.api.CredWriteW.restype = BOOL
        self.api.CredDeleteW.argtypes = (LPWSTR, DWORD, DWORD)
        self.api.CredDeleteW.restype = BOOL
        self.api.CredFree.argtypes = (c.c_void_p,)
        self.api.CredFree.restype = None

    def ler(self, alvo):
        import ctypes as c
        p = c.POINTER(self.tipo)()
        if not self.api.CredReadW(alvo, _GENERICA, 0, c.byref(p)):
            if c.get_last_error() == _NAO_ENCONTRADA:
                return None
            raise OSError(_ERRO)
        try:
            cred = p.contents
            exigir(cred.CredentialBlob and 0 < cred.CredentialBlobSize <= _LIMITE, _ERRO)
            return c.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
        finally:
            self.api.CredFree(p)

    def gravar(self, alvo, dados):
        import ctypes as c
        exigir(len(dados) <= _LIMITE, _ERRO)
        bloco = c.create_string_buffer(dados)
        try:
            cred = self.tipo(Type=_GENERICA, Persist=_PERSISTIR_NESTE_PC, TargetName=alvo,
                             UserName="Quantirect", CredentialBlobSize=len(dados),
                             CredentialBlob=c.addressof(bloco))
            if not self.api.CredWriteW(c.byref(cred), 0):
                raise OSError(_ERRO)
        finally:
            c.memset(bloco, 0, c.sizeof(bloco))

    def apagar(self, alvo):
        if not self.api.CredDeleteW(alvo, _GENERICA, 0):
            raise OSError(_ERRO)


def _sistema():
    if os.name == "nt":
        try:
            return _Windows()
        except (ImportError, OSError, AttributeError):
            pass
    return None


class Cofre:
    def __init__(self, arquivo, limites):
        self.sistema = _sistema()
        self.limites = limites
        self.alvo = "Quantirect/Azure/v1/" + sha(os.path.normcase(str(arquivo.resolve())))

    def _ler(self):
        exigir(self.sistema, _ERRO)
        try:
            dados = self.sistema.ler(self.alvo)
            if dados is None:
                return "", None
            perfil = ler(dados)
            exigir(isinstance(perfil, dict) and perfil.pop("diario") == self.alvo, _ERRO)
            revisao = perfil.pop("revisao")
            exigir(re.fullmatch("[0-9a-f]{32}", revisao), _ERRO)
            return revisao, Configuracao.painel(perfil, self.limites)
        except (OSError, KeyError, ValueError, TypeError, RecursionError):
            raise ValueError(_ERRO) from None

    def status(self):
        if not self.sistema:
            return None
        with _TRAVA:
            try:
                revisao, cfg = self._ler()
            except ValueError:
                return {"estado": "indisponivel"}
            perfil = None
            if cfg:
                perfil = dict(revisao=revisao, endpoint=cfg.endpoint,
                              implantacao=cfg.implantacao, auth=cfg.auth)
            return dict(estado="disponivel", perfil=perfil)

    def usar(self, revisao, *, esquecer=False):
        with _TRAVA:
            atual, cfg = self._ler()
            exigir(cfg and revisao == atual, _MUDOU)
            if esquecer:
                try:
                    self.sistema.apagar(self.alvo)
                except OSError:
                    raise ValueError(_ERRO) from None
                return None
            return cfg

    def salvar(self, cfg, revisao):
        with _TRAVA:
            atual, _ = self._ler()
            exigir(atual == revisao, _MUDOU)
            dados = bytes_json(dict(diario=self.alvo, revisao=token_hex(16), endpoint=cfg.endpoint,
                                    implantacao=cfg.implantacao, auth=cfg.auth, chave=cfg.chave))
            try:
                self.sistema.gravar(self.alvo, dados)
            except OSError:
                raise ValueError(_ERRO) from None
