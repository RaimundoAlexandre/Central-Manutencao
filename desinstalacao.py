"""Desinstalação por identidade explícita e revisão recuperável de resíduos."""
import ctypes
import os
import re
import stat
import subprocess
import time
import uuid
from pathlib import Path
from datetime import datetime
import winreg
from manutencao import programas
from sistema import SYS, DATA, package, package_rows, run
from residuos import analisar_detalhado, registrar_removidos, remover, _aliases, _normal, PROTEGIDOS

CAMPOS=("PSPath","DisplayName","DisplayVersion","Publisher","InstallLocation","UninstallString","WindowsInstaller","PSChildName")
GUID=re.compile(r"\{[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\}")

def assinatura(r):
    """Identidade completa da entrada registrada; não confia em nome aproximado."""
    return tuple(r.get(k) for k in CAMPOS)

def inventario_completo():
    """Falha fechada se a consulta não puder identificar cada entrada."""
    rows=programas()
    if not isinstance(rows,list) or any(not isinstance(r,dict) or not r.get("PSPath") for r in rows):
        raise RuntimeError("Inventário incompleto; atualize antes de desinstalar.")
    return rows

def _argumentos(resto):
    """Interpreta argumentos na convenção Windows, sem acionar um shell."""
    if not resto.strip():return []
    f=ctypes.windll.shell32.CommandLineToArgvW
    f.argtypes=[ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_int)]
    f.restype=ctypes.POINTER(ctypes.c_wchar_p)
    n=ctypes.c_int()
    p=f("app.exe "+resto,ctypes.byref(n))
    if not p:raise ValueError("Argumentos inválidos.")
    try:return [p[i] for i in range(1,n.value)]
    finally:
        free=ctypes.windll.kernel32.LocalFree
        free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p
        free(p)

def _local(valor):
    """Aceita caminho absoluto local sem componentes relativos ou ADS."""
    p=Path(os.path.expandvars(str(valor or "").strip().strip('"')))
    if not p.is_absolute() or not re.fullmatch(r"[A-Za-z]:",p.drive) or ".." in p.parts or any(":" in x for x in p.parts[1:]):
        return None
    return p

def _exe_seguro(p,registro):
    """Executável local em pasta de instalação não compartilhada, sem redirecionamentos."""
    if p is None or p.suffix.casefold()!=".exe":return False
    if p.name.casefold() in {"cmd.exe","powershell.exe","pwsh.exe","rundll32.exe","regsvr32.exe","mshta.exe","wscript.exe","cscript.exe","explorer.exe","msiexec.exe","reg.exe"}:return False
    roots=[Path(os.environ[k]) for k in ("ProgramFiles","ProgramFiles(x86)","ProgramW6432") if os.environ.get(k)]
    local=_local(registro.get("InstallLocation"))
    if not any(root in p.parents and len(p.relative_to(root).parts)>=2 and _normal(p.relative_to(root).parts[0]) not in PROTEGIDOS for root in roots):return False
    if local and local not in p.parents:return False
    try:
        return p.is_file() and all(not stat.S_ISLNK(x.lstat().st_mode) and not getattr(x.lstat(),"st_file_attributes",0)&0x400 for x in (*p.parents,p))
    except OSError:return False

def comando(registro):
    """Retorna MSI por GUID ou executável registrado explicitamente; nunca adivinha."""
    raw=str(registro.get("UninstallString") or "").strip()
    if not raw or any(c in raw for c in "\0\r\n"):return None
    g=GUID.fullmatch(str(registro.get("PSChildName") or ""))
    msi=re.match(r'(?i)^(?:"[^"]*\\msiexec\.exe"|(?:[a-z]:\\[^"]*\\)?msiexec(?:\.exe)?)\s+',raw)
    if str(registro.get("WindowsInstaller"))=="1" and g and msi:
        return [str(SYS/"msiexec.exe"),"/x",g.group(),"/norestart"]
    m=re.match(r'^"([^"]+\.exe)"(?:\s+(.*))?$',raw,re.I) if raw.startswith('"') else re.match(r'^(.+?\.exe)(?:\s+(.*))?$',raw,re.I)
    if not m:return None
    exe=_local(m.group(1))
    if exe is None or not _exe_seguro(exe,registro):return None
    try:return [str(exe),*_argumentos(m.group(2) or "")]
    except (ValueError,OSError):return None

def registro_removido(pspath):
    """Confere a ausência da entrada após código de saída zero; tolera atraso curto.

    Reconsulta apenas se ainda consta no inventário. Não apaga a entrada nem
    interpreta o sucesso do desinstalador como prova de remoção total.
    """
    for tentativa in range(3):
        if not any(x["PSPath"]==pspath for x in inventario_completo()):return True
        if tentativa<2:time.sleep(0.75)
    return False

def desinstalar_alvos(alvos,profunda):
    """Processa alvos sequencialmente, interrompendo em falha ou ausência não confirmada."""
    removidos=[];mensagens=[]
    for registro,identidade in alvos:
        nome=registro["DisplayName"]
        try:
            atuais=inventario_completo()
            matches=[r for r in atuais if r["PSPath"]==registro.get("PSPath")]
            if len(matches)!=1 or assinatura(matches[0])!=assinatura(registro):
                raise RuntimeError("Registro alterado; atualize a lista.")
            if identidade:
                ident=identidade[1]
                encontrados=[tuple(x) for x in package_rows("list",timeout=60) if len(x)>1 and x[1].casefold()==ident.casefold()]
                if encontrados!=[tuple(identidade)]:raise RuntimeError("Identidade WinGet alterada; atualize a lista.")
                package("uninstall",ident)
            else:
                args=comando(matches[0])
                if not args:raise RuntimeError("Comando registrado não elegível. Use o desinstalador clássico.")
                r=subprocess.run(args,executable=args[0],shell=False,cwd=str(SYS))
                if r.returncode in (1641,3010):raise RuntimeError("Reinício necessário; limpeza profunda adiada.")
                if r.returncode!=0:raise RuntimeError(f"Desinstalador cancelado ou falhou (código {r.returncode}).")
            if not registro_removido(registro["PSPath"]):
                raise RuntimeError("O desinstalador terminou sem erro, mas a entrada ainda consta no Registro. Remoção integral não confirmada; atualize a lista.")
            removidos.append(registro);mensagens.append(nome+": remoção confirmada.")
        except Exception as e:
            mensagens.append(nome+": "+str(e).splitlines()[0][:300]);break
    if removidos:
        try:registrar_removidos(removidos)
        except OSError:mensagens.append("Não foi possível salvar o histórico de resíduos.")
    itens=[];tamanhos={};chaves=[]
    if profunda and removidos:
        try:
            itens,_,tamanhos=analisar_detalhado(removidos)
            chaves=chaves_residuais(removidos)
        except Exception as e:mensagens.append("Análise incompleta: "+str(e).splitlines()[0][:200])
    return mensagens,removidos,itens,tamanhos,chaves

def _nome_chave(v):
    """Somente um componente de chave inequívoco, não um caminho arbitrário."""
    return isinstance(v,str) and bool(v.strip()) and len(_normal(v))>=4 and _normal(v) not in PROTEGIDOS and not any(c in v for c in "\\/\0\r\n")

def _leitura_chave(hive,path,local):
    """Somente folhas com valor de caminho que confirma a instalação original."""
    try:
        with winreg.OpenKey(hive,path,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k:
            sub,n,stamp=winreg.QueryInfoKey(k)
            if sub or n>100:return None
            vals=tuple(winreg.EnumValue(k,i) for i in range(n))
            if not any(isinstance(v,str) and (p:=_local(v)) and (p==local or local in p.parents) for _,v,_ in vals):return None
            return stamp,repr(vals)
    except OSError:return None

def chaves_residuais(registros):
    """Identifica folhas exatas Software\\fabricante\\produto, sem chaves comuns."""
    ativos=inventario_completo();res=[]
    for r in registros:
        nome=r.get("DisplayName");fabricante=r.get("Publisher");local=_local(r.get("InstallLocation"))
        if not local or not _nome_chave(nome) or not _nome_chave(fabricante) or _normal(nome)==_normal(fabricante):continue
        aliases=_aliases(nome)
        if any(any(a in b or b in a for a in aliases for b in _aliases(x.get("DisplayName") or "") if b) or
               ((p:=_local(x.get("InstallLocation"))) and (p==local or p in local.parents or local in p.parents)) for x in ativos):continue
        for hive,prefix,base in ((winreg.HKEY_CURRENT_USER,"HKCU","Software"),(winreg.HKEY_LOCAL_MACHINE,"HKLM","Software"),(winreg.HKEY_LOCAL_MACHINE,"HKLM",r"Software\WOW6432Node")):
            path=base+"\\"+fabricante+"\\"+nome
            sig=_leitura_chave(hive,path,local)
            if sig:res.append((prefix+"\\"+path,hive,path,sig))
    return res

def limpar_residuos(registros,itens,identidades,chaves):
    """Revalida novamente; exporta a chave individual antes de sua exclusão."""
    estado,msg=remover(itens,identidades,registros)
    atuais={x[0]:x for x in chaves_residuais(registros)}
    excluidas=0
    for item in chaves:
        if atuais.get(item[0])!=item:continue
        key,hive,path,sig=item
        try:
            pasta=DATA/"backup-registro";pasta.mkdir(parents=True,exist_ok=True)
            backup=pasta/(datetime.now().strftime("%Y%m%d-%H%M%S-")+uuid.uuid4().hex+".reg")
            run([SYS/"reg.exe","export",key,str(backup),"/y"],timeout=30)
            if not backup.is_file() or backup.stat().st_size==0 or item not in chaves_residuais(registros):continue
            winreg.DeleteKeyEx(hive,path,winreg.KEY_WOW64_64KEY,0);excluidas+=1
        except Exception:continue
    return ("Concluído" if estado=="Concluído" and excluidas==len(chaves) else "Parcial"),msg+f"\nChaves com backup: {excluidas}; ignoradas: {len(chaves)-excluidas}. Backups em {DATA/'backup-registro'}."
