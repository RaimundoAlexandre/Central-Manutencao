"""Referências inválidas com revisão individual e revalidação; sem backup automático."""
import os
import re
import ctypes
from dataclasses import dataclass
from pathlib import Path

APP = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"


@dataclass(frozen=True)
class Entrada:
    hive: int
    view: int
    chave: str
    nome: str
    valor: str
    tipo: int
    categoria: str
    excluir_chave: bool = False


def caminho_exe(valor):
    """Não interpreta comandos, variáveis não resolvidas, MSI ou caminhos relativos."""
    t = os.path.expandvars(str(valor).strip())
    m = re.match(r'^"([^"]+\.exe)"(?:\s|$)|^([A-Za-z]:\\[^"]*?\.exe)(?:\s|$)', t, re.I)
    return Path(m.group(1) or m.group(2)) if m else None


def ausente(p):
    if not p or not p.is_absolute() or not re.fullmatch(r"[A-Za-z]:", p.drive):
        return False
    if ctypes.windll.kernel32.GetDriveTypeW(p.anchor) != 3:
        return False
    try:
        p.stat()
    except FileNotFoundError:
        # Diferencia caminho realmente ausente de unidade offline/permissões.
        try:
            Path(p.anchor).stat()
        except OSError:
            return False
        return True
    except OSError:
        return False
    return False


def _verificar(w, hive, view, chave, nome, categoria, falha=None):
    try:
        with w.OpenKey(hive, chave, 0, w.KEY_READ | view) as k:
            valor, tipo = w.QueryValueEx(k, nome)
            if tipo not in (w.REG_SZ, w.REG_EXPAND_SZ) or not isinstance(valor, str):
                return None
            p = caminho_exe(valor)
            if not ausente(p):
                return None
            excluir = categoria in ("Caminhos de aplicativos", "Desinstaladores ausentes")
            if excluir:
                sub, vals, _ = w.QueryInfoKey(k)
                if sub:
                    return None
                nomes = {w.EnumValue(k, i)[0].casefold() for i in range(vals)}
                if categoria == "Caminhos de aplicativos":
                    if not nomes <= {"", "path"}:
                        return None
                else:
                    # Só entradas não MSI com desinstalador E diretório de instalação ausentes.
                    # Evita remover entradas MSI, componentes do Windows e produtos compartilhados.
                    if re.fullmatch(r"\{[0-9a-fA-F-]+\}", chave.rsplit("\\",1)[-1]):
                        return None
                    if "windowsinstaller" in nomes or "systemcomponent" in nomes or "parentkeyname" in nomes:
                        return None
                    local = w.QueryValueEx(k, "InstallLocation")[0]
                    if not ausente(Path(os.path.expandvars(str(local).strip('"')))):
                        return None
            return Entrada(hive, view, chave, nome, valor, tipo, categoria, excluir)
    except FileNotFoundError:
        return None
    except OSError:
        if falha is not None:
            falha()
        return None
    except ValueError:
        return None


def analisar():
    import winreg as w
    encontrados, total, falhas = [], 0, 0
    vistos = set()
    def contar_falha():
        nonlocal falhas
        falhas += 1
    for hive in (w.HKEY_CURRENT_USER, w.HKEY_LOCAL_MACHINE):
        for view in (w.KEY_WOW64_64KEY, w.KEY_WOW64_32KEY):
            for base, categoria in ((APP, "Caminhos de aplicativos"), (RUN, "Inicialização"), (UNINSTALL, "Desinstaladores ausentes")):
                try:
                    with w.OpenKey(hive, base, 0, w.KEY_READ | view) as k:
                        sub, vals, _ = w.QueryInfoKey(k)
                        alvos = [(base, w.EnumValue(k,i)[0]) for i in range(vals)] if base == RUN else [
                            (base+"\\"+w.EnumKey(k,i), "" if base == APP else "UninstallString") for i in range(sub)]
                except FileNotFoundError:
                    continue
                except OSError:
                    falhas += 1; continue
                for chave, nome in alvos:
                    total += 1
                    entrada = _verificar(w, hive, view, chave, nome, categoria, contar_falha)
                    if entrada:
                        # Mantém as duas visões de HKLM distintas. Em HKCU, Run é compartilhada.
                        ident = (hive, 0 if hive == w.HKEY_CURRENT_USER else view, chave.casefold(), nome.casefold(), entrada.valor)
                        if ident not in vistos:
                            encontrados.append(entrada); vistos.add(ident)
    return encontrados, total, falhas


def corrigir(itens):
    import winreg as w
    removidos = 0
    for e in itens:
        if _verificar(w,e.hive,e.view,e.chave,e.nome,e.categoria) != e:
            continue
        try:
            if e.excluir_chave:
                w.DeleteKeyEx(e.hive, e.chave, e.view, 0)
            else:
                with w.OpenKey(e.hive, e.chave, 0, w.KEY_SET_VALUE | e.view) as k:
                    w.DeleteValue(k, e.nome)
            removidos += 1
        except OSError:
            pass
    return ("Concluído" if removidos == len(itens) else "Parcial",
            f"Referências removidas: {removidos}. Ignoradas: {len(itens)-removidos}.")
