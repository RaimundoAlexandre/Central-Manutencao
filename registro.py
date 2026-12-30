"""Referências inválidas com revisão individual e revalidação; com backup anterior à exclusão."""
import os
import re
import ctypes
import uuid
from datetime import datetime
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


def _snapshot(w,e,k):
    """Captura somente valores que serão removidos, sem reinterpretar seus tipos."""
    if not e.excluir_chave:
        valor,tipo=w.QueryValueEx(k,e.nome)
        return ((e.nome,valor,tipo),)
    antes=w.QueryInfoKey(k)
    if antes[0]:raise ValueError("A chave ganhou subchaves.")
    valores=tuple(sorted((w.EnumValue(k,i) for i in range(antes[1])),key=lambda x:x[0].casefold()))
    if w.QueryInfoKey(k)!=antes:raise ValueError("A chave mudou durante a leitura.")
    return valores


def _reg_bytes(w,e,valores):
    """Gera backup .reg UTF-16LE da visão selecionada; tipos desconhecidos bloqueiam a exclusão."""
    raiz={w.HKEY_CURRENT_USER:"HKEY_CURRENT_USER",w.HKEY_LOCAL_MACHINE:"HKEY_LOCAL_MACHINE"}[e.hive]
    if any(c in e.chave for c in "\r\n\0[]"):raise ValueError("Caminho de Registro inválido.")
    def aspas(t):
        if any(c in t for c in "\r\n\0"):raise ValueError("Texto não representável.")
        return '"'+t.replace('\\','\\\\').replace('"','\\"')+'"'
    def hexadecimal(tipo,raw):
        prefixo="hex:" if tipo==w.REG_BINARY else f"hex({tipo:x}):"
        # Continua linhas longas no formato utilizado pelo Regedit.
        partes=[",".join(f"{b:02x}" for b in raw[i:i+24]) for i in range(0,len(raw),24)]
        return prefixo+(",\\\r\n  ".join(partes))
    linhas=["Windows Registry Editor Version 5.00","","["+raiz+"\\"+e.chave+"]"]
    for nome,valor,tipo in valores:
        chave=aspas(nome) if nome else "@"
        if tipo in (w.REG_SZ,w.REG_EXPAND_SZ):
            if not isinstance(valor,str) or "\0" in valor:raise ValueError("Texto inválido.")
            dado=aspas(valor) if tipo==w.REG_SZ and not any(c in valor for c in "\r\n") else hexadecimal(tipo,(valor+"\0").encode("utf-16-le"))
        elif tipo==w.REG_DWORD and type(valor) is int and 0<=valor<2**32:dado=f"dword:{valor:08x}"
        elif tipo==w.REG_QWORD and type(valor) is int and 0<=valor<2**64:dado=hexadecimal(tipo,valor.to_bytes(8,"little"))
        elif tipo==w.REG_MULTI_SZ and isinstance(valor,list) and all(isinstance(x,str) and "\0" not in x for x in valor):
            dado=hexadecimal(tipo,("\0".join(valor)+"\0\0").encode("utf-16-le"))
        elif tipo in (w.REG_BINARY,w.REG_NONE) and isinstance(valor,bytes):dado=hexadecimal(tipo,valor)
        else:raise ValueError("Tipo de Registro não suportado no backup.")
        linhas.append(chave+"="+dado)
    return b"\xff\xfe"+("\r\n".join(linhas)+"\r\n\r\n").encode("utf-16-le")


def _backup(w,e,valores,pasta):
    """Persiste antes de modificar o Registro; o nome indica a visão para importação manual."""
    bits={w.KEY_WOW64_32KEY:32,w.KEY_WOW64_64KEY:64}[e.view]
    dados=_reg_bytes(w,e,valores)
    pasta.mkdir(parents=True,exist_ok=True)
    caminho=pasta/(datetime.now().strftime("%Y%m%d-%H%M%S-")+uuid.uuid4().hex+f"-reg{bits}.reg")
    criado=False
    try:
        with caminho.open("xb") as f:
            criado=True
            f.write(dados);f.flush();os.fsync(f.fileno())
        if caminho.read_bytes()!=dados:raise OSError("Backup não confirmado.")
    except OSError:
        if criado:
            try:caminho.unlink()
            except OSError:pass
        raise
    return caminho


def corrigir(itens):
    """Nenhuma referência é excluída sem cópia válida e nova conferência do alvo."""
    import winreg as w
    from sistema import DATA
    pasta=DATA/"backup-registro"
    removidos=0;falhas=[]
    for e in itens:
        try:
            if _verificar(w,e.hive,e.view,e.chave,e.nome,e.categoria)!=e:continue
            acesso=w.KEY_READ | e.view | (0 if e.excluir_chave else w.KEY_SET_VALUE)
            with w.OpenKey(e.hive,e.chave,0,acesso) as k:
                antes=_snapshot(w,e,k)
                if not any(n.casefold()==e.nome.casefold() and v==e.valor and t==e.tipo for n,v,t in antes):continue
                _backup(w,e,antes,pasta)
                if _verificar(w,e.hive,e.view,e.chave,e.nome,e.categoria)!=e or _snapshot(w,e,k)!=antes:
                    continue
                if e.excluir_chave:
                    w.DeleteKeyEx(e.hive,e.chave,e.view,0)
                else:w.DeleteValue(k,e.nome)
                removidos+=1
        except (OSError,ValueError,KeyError,UnicodeError) as erro:
            falhas.append(f"{e.chave}: {erro}")
    msg=f"Referências removidas com backup: {removidos}. Ignoradas: {len(itens)-removidos}."
    msg+=f"\nBackups: {pasta}. A visão (reg32/reg64) está no nome; revise antes de restaurar com reg import \"<arquivo>\" /reg:32 ou /reg:64."
    if falhas:msg+="\n"+"\n".join(falhas)
    return ("Concluído" if removidos==len(itens) else "Parcial",msg)
