"""Executa ferramentas de mídia com token Windows de usuário comum.

O auxiliar mantém os pipes e o código de saída; encerrar o auxiliar encerra
também sua árvore em um Job Object. Não existe fallback administrativo.
"""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import subprocess
import sys


def comando(exe,args):
    """Preserva argumentos individuais e encaminha ao auxiliar local, sem shell."""
    if sys.platform!="win32":raise OSError("Requer Windows.")
    if not C.windll.shell32.IsUserAnAdmin():return [str(exe),*map(str,args)]
    entrada=[] if getattr(sys,"frozen",False) else [str(Path(__file__).resolve())]
    return [sys.executable,*entrada,"--run-restricted",str(exe),*map(str,args)]


def _executar(exe,args):
    """Token primário filtrado explicitamente + integridade média; só retoma filho associado a um Job."""
    k=C.WinDLL("kernel32",use_last_error=True)
    a=C.WinDLL("advapi32",use_last_error=True)
    H=W.HANDLE;P=C.c_void_p;D=W.DWORD;B=W.BOOL;S=C.c_size_t
    def api(dll,n,ret,types):
        fn=getattr(dll,n);fn.restype=ret;fn.argtypes=types;return fn
    def ok(v):
        if not v:raise C.WinError(C.get_last_error())
        return v
    close=api(k,"CloseHandle",B,[H])
    current=api(k,"GetCurrentProcess",H,[])
    localfree=api(k,"LocalFree",P,[P])
    sid_from=api(a,"ConvertStringSidToSidW",B,[W.LPCWSTR,C.POINTER(P)])
    sid_len=api(a,"GetLengthSid",D,[P])
    set_token=api(a,"SetTokenInformation",B,[H,D,P,D])
    get_token=api(a,"GetTokenInformation",B,[H,D,P,D,C.POINTER(D)])
    equal_sid=api(a,"EqualSid",B,[P,P])
    dup_token=api(a,"DuplicateToken",B,[H,D,C.POINTER(H)])
    member=api(a,"CheckTokenMembership",B,[H,P,C.POINTER(B)])
    open_token=api(a,"OpenProcessToken",B,[H,D,C.POINTER(H)])
    get_std=api(k,"GetStdHandle",H,[D])
    dup=api(k,"DuplicateHandle",B,[H,H,H,C.POINTER(H),D,B,D])
    create_job=api(k,"CreateJobObjectW",H,[P,W.LPCWSTR])
    set_job=api(k,"SetInformationJobObject",B,[H,D,P,D])
    init=api(k,"InitializeProcThreadAttributeList",B,[P,D,D,C.POINTER(S)])
    attr=api(k,"UpdateProcThreadAttribute",B,[P,D,S,P,S,P,P])
    free_attr=api(k,"DeleteProcThreadAttributeList",None,[P])
    wait=api(k,"WaitForSingleObject",D,[H,D])
    resume=api(k,"ResumeThread",D,[H])
    exit_code=api(k,"GetExitCodeProcess",B,[H,C.POINTER(D)])
    class Label(C.Structure):
        _fields_=[("Sid",P),("Attributes",D)]
    class Luid(C.Structure):
        _fields_=[("LowPart",D),("HighPart",W.LONG)]
    class Priv(C.Structure):
        _fields_=[("Luid",Luid),("Attributes",D)]
    class Privs(C.Structure):
        _fields_=[("Count",D),("Privileges",Priv*1)]
    restrict=api(a,"CreateRestrictedToken",B,[H,D,D,C.POINTER(Label),D,C.POINTER(Priv),D,C.POINTER(Label),C.POINTER(H)])
    lookup=api(a,"LookupPrivilegeValueW",B,[W.LPCWSTR,W.LPCWSTR,C.POINTER(Luid)])
    class Basic(C.Structure):
        _fields_=[("PerProcessUserTimeLimit",C.c_int64),("PerJobUserTimeLimit",C.c_int64),("LimitFlags",D),
                  ("MinimumWorkingSetSize",S),("MaximumWorkingSetSize",S),("ActiveProcessLimit",D),
                  ("Affinity",S),("PriorityClass",D),("SchedulingClass",D)]
    class Extended(C.Structure):
        _fields_=[("Basic",Basic),("IoCounters",C.c_uint64*6),("ProcessMemoryLimit",S),("JobMemoryLimit",S),
                  ("PeakProcessMemoryUsed",S),("PeakJobMemoryUsed",S)]
    class Startup(C.Structure):
        _fields_=[("cb",D),("lpReserved",W.LPWSTR),("lpDesktop",W.LPWSTR),("lpTitle",W.LPWSTR),
                  ("dwX",D),("dwY",D),("dwXSize",D),("dwYSize",D),("dwXCountChars",D),("dwYCountChars",D),
                  ("dwFillAttribute",D),("dwFlags",D),("wShowWindow",W.WORD),("cbReserved2",W.WORD),
                  ("lpReserved2",P),("hStdInput",H),("hStdOutput",H),("hStdError",H)]
    class StartupEx(C.Structure):
        _fields_=[("StartupInfo",Startup),("lpAttributeList",P)]
    class Process(C.Structure):
        _fields_=[("hProcess",H),("hThread",H),("dwProcessId",D),("dwThreadId",D)]
    create=api(a,"CreateProcessAsUserW",B,[H,W.LPCWSTR,W.LPWSTR,P,P,B,D,P,W.LPCWSTR,C.POINTER(StartupEx),C.POINTER(Process)])
    original=H();token=H();child_token=H();medium=P();sids=[];dominio=[]
    # Administradores, Power Users e demais grupos locais de operadores.
    alias_privilegiados=(544,547,548,549,550,551,552,556,569,578)
    # RIDs de grupos privilegiados de domínio (Domain/Enterprise/Schema Admins,
    # Account/Server Operators locais são cobertos acima; DnsAdmins é personalizado).
    dominio_privilegiados={512,516,518,519,520,521,526,527}
    get_count=api(a,"GetSidSubAuthorityCount",C.POINTER(C.c_ubyte),[P])
    get_sub=api(a,"GetSidSubAuthority",C.POINTER(D),[P,D])
    class Groups(C.Structure):
        _fields_=[("Count",D),("Groups",Label*1)]
    traverse=Luid()
    job=None;handles=[];attrs=None;inicializado=False;pi=Process()
    def dados_token(t,classe):
        tamanho=D();get_token(t,classe,None,0,C.byref(tamanho))
        if not tamanho.value:raise OSError("Informações do token indisponíveis.")
        buf=C.create_string_buffer(tamanho.value);ok(get_token(t,classe,buf,tamanho,C.byref(tamanho)))
        return buf
    def privilegios(t):
        buf=dados_token(t,3)  # TokenPrivileges
        count=C.cast(buf,C.POINTER(Privs)).contents.Count
        offset=Privs.Privileges.offset
        if offset+count*C.sizeof(Priv)>len(buf):raise OSError("Lista de privilégios inválida.")
        return [Priv.from_buffer_copy(buf,offset+i*C.sizeof(Priv)) for i in range(count)]
    def basico(p):
        return (p.Luid.LowPart,p.Luid.HighPart)==(traverse.LowPart,traverse.HighPart)
    def verificar_token(t):
        """Verifica direitos efetivos, não apenas metadado de elevação de UAC."""
        restr=D();n=D();tmp=H()
        ok(get_token(t,21,C.byref(restr),C.sizeof(restr),C.byref(n))) # TokenHasRestrictions
        if not restr.value:raise PermissionError("Token sem filtro recusado.")
        ok(dup_token(t,2,C.byref(tmp)))
        try:
            for sid in [*sids,*dominio]:
                m=B();ok(member(tmp,sid,C.byref(m)))
                if m.value:raise PermissionError("Grupo administrativo ativo recusado.")
        finally:close(tmp)
        if any(not basico(p) for p in privilegios(t)):raise PermissionError("Privilégio adicional recusado.")
        buf=dados_token(t,25)
        if not equal_sid(C.cast(buf,C.POINTER(Label)).contents.Sid,medium):raise PermissionError("Integridade média não confirmada.")
    try:
        # Usa o token primário do próprio chamador: a documentação prevê
        # CreateProcessAsUser sem SeAssignPrimaryTokenPrivilege nesse caso.
        ok(open_token(current(),0x008B,C.byref(original))) # ASSIGN_PRIMARY|DUPLICATE|QUERY|ADJUST_DEFAULT
        ok(sid_from("S-1-16-8192",C.byref(medium)))  # integridade média
        for rid in alias_privilegiados:
            sid=P();ok(sid_from(f"S-1-5-32-{rid}",C.byref(sid)));sids.append(sid)
        # Remove também os grupos administrativos de domínio, se presentes.
        # O buffer do TokenGroups permanece vivo até o fim do bloco try.
        grupos_buf=dados_token(original,2)
        count=C.cast(grupos_buf,C.POINTER(Groups)).contents.Count
        offset=Groups.Groups.offset
        if offset+count*C.sizeof(Label)>len(grupos_buf):raise OSError("Lista de grupos inválida.")
        grupos_orig=[Label.from_buffer_copy(grupos_buf,offset+i*C.sizeof(Label)) for i in range(count)]
        dominio=[]
        for g in grupos_orig:
            n=get_count(g.Sid).contents.value
            if n==5 and get_sub(g.Sid,0).contents.value==21 and get_sub(g.Sid,n-1).contents.value in dominio_privilegiados:
                dominio.append(g.Sid)
        ok(lookup(None,"SeChangeNotifyPrivilege",C.byref(traverse)))
        grupos=(Label*(len(sids)+len(dominio)))(*(Label(sid,0) for sid in [*sids,*dominio]))
        remover=[p for p in privilegios(original) if not basico(p)]
        direitos=(Priv*len(remover))(*remover)
        ok(restrict(original,0,len(grupos),grupos,len(direitos),direitos if remover else None,0,None,C.byref(token)))
        lab=Label(medium,0x20)  # SE_GROUP_INTEGRITY
        ok(set_token(token,25,C.byref(lab),C.sizeof(lab)+sid_len(medium)))
        verificar_token(token)
        job=ok(create_job(None,None));lim=Extended();lim.Basic.LimitFlags=0x2000  # KILL_ON_JOB_CLOSE
        ok(set_job(job,9,C.byref(lim),C.sizeof(lim)))
        # Apenas os três pipes/arquivos explicitamente fornecidos pelo chamador.
        for ident in (-10,-11,-12):
            h=get_std(ident & 0xffffffff)
            if not h or h==P(-1).value:raise OSError("Canal padrão indisponível.")
            novo=H();ok(dup(current(),h,current(),C.byref(novo),0,True,2));handles.append(novo)
        lista=(H*3)(*(h.value for h in handles));jobs=(H*1)(job)
        tamanho=S();init(None,2,0,C.byref(tamanho))
        if not tamanho.value:raise OSError("Lista de atributos indisponível.")
        attrs=C.create_string_buffer(tamanho.value);ok(init(attrs,2,0,C.byref(tamanho)));inicializado=True
        ok(attr(attrs,0,0x20002,lista,C.sizeof(lista),None,None)) # HANDLE_LIST
        ok(attr(attrs,0,0x2000D,jobs,C.sizeof(jobs),None,None)) # JOB_LIST (Windows 10+)
        si=StartupEx();si.StartupInfo.cb=C.sizeof(si);si.StartupInfo.dwFlags=0x101;si.StartupInfo.wShowWindow=0
        si.StartupInfo.hStdInput,si.StartupInfo.hStdOutput,si.StartupInfo.hStdError=[h.value for h in handles]
        si.lpAttributeList=C.cast(attrs,P)
        linha=C.create_unicode_buffer(subprocess.list2cmdline([str(exe),*args]))
        # CREATE_SUSPENDED | EXTENDED_STARTUPINFO_PRESENT | DETACHED_PROCESS
        # CREATE_NO_WINDOW cria um console oculto e pode falhar com token filtrado.
        ok(create(token,str(exe),linha,None,None,True,0x0008000C,None,str(Path(exe).parent),C.byref(si),C.byref(pi)))
        ok(open_token(pi.hProcess,0x000A,C.byref(child_token))) # QUERY + DUPLICATE
        verificar_token(child_token)
        if resume(pi.hThread)==0xffffffff:raise C.WinError(C.get_last_error())
        if wait(pi.hProcess,0xffffffff)!=0:raise C.WinError(C.get_last_error())
        code=D();ok(exit_code(pi.hProcess,C.byref(code)))
        return code.value
    finally:
        # Fecha primeiro o Job: em erro/cancelamento nenhum descendente sobrevive.
        if job:close(job)
        if inicializado:free_attr(attrs)
        for h in [pi.hThread,pi.hProcess,child_token,token,original,*handles]:
            if h:close(h)
        for sid in [medium,*sids]:
            if sid:localfree(sid)


def executar_argumentos(args):
    """Entrada privada: aceita somente os executáveis de mídia já reconhecidos."""
    try:
        from ferramentas import _valid,TOOLS
        exe=Path(args[0])
        permitidos={nome.casefold() for k in ("yt","ff","probe","deno") for nome in TOOLS[k][1]}
        if exe.name.casefold() not in permitidos or not exe.is_absolute() or not _valid(exe):
            raise ValueError("Executável de mídia não autorizado.")
        return _executar(exe,args[1:])
    except Exception as erro:
        # O executável PyInstaller é GUI; stderr Python pode ser None.
        try:
            k=C.WinDLL("kernel32",use_last_error=True)
            k.GetStdHandle.restype=W.HANDLE;k.GetStdHandle.argtypes=[W.DWORD]
            k.WriteFile.restype=W.BOOL;k.WriteFile.argtypes=[W.HANDLE,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
            msg=("Não foi possível iniciar em modo não administrativo: "+str(erro)+"\r\n").encode("utf-8")
            n=W.DWORD();k.WriteFile(k.GetStdHandle(0xfffffff4),C.create_string_buffer(msg),len(msg),C.byref(n),None)
        except Exception:pass
        return 1


if __name__=="__main__":
    if len(sys.argv)>=3 and sys.argv[1]=="--run-restricted":sys.exit(executar_argumentos(sys.argv[2:]))
    sys.exit(1)
