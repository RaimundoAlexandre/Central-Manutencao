"""Auditoria local de defesa e persistência; evidência, não certificação de ausência de malware.

Nenhum código de terceiros é executado. Consultas não alteram configurações; correções
são individuais, explícitas e revalidadas. Indicadores exatos são extensíveis por revisão.
"""
from dataclasses import dataclass, field
from datetime import datetime
import base64
import hashlib
import json
import ntpath
import os
import re
import stat
from pathlib import Path

# Indicadores públicos verificados; não são uma base universal de assinaturas.
FONTE_HIJACK = "https://rogueauthority.org/signed-marvell-raid-utility-msbuild-loader"
IOC = {
    "e98126909c5d2ea0d1f744ba7be5ff5ac6253f89e6468aa3594b3705813a4c66": ("HijackLoader", FONTE_HIJACK),
    "8eed6ceeceed6e610ceea86675bbe268ff82e1bf1ba45c83a356a9e0be29b89f": ("HijackLoader", FONTE_HIJACK),
    "2cb6a818f929c3c175db6e7c39cb26c5bfc9f318e3f90493293af79bb2c2bc60": ("HijackLoader", FONTE_HIJACK),
    "e4765f3d293f969916e61c756691868b1c8f530e7e00abffca16b95fec4fdcf4": ("HijackLoader", FONTE_HIJACK),
    "a86733c70d1eed6bbcd4e587ada4580289abc740187eb7cefff3b1a41b4d0434": ("HijackLoader", FONTE_HIJACK),
    "28392302b64af9777f23b2d44222bf584bbe66bf94f1d7c0c8147febe4f2cb07": ("HijackLoader", FONTE_HIJACK),
    "3500f12e1f73ff0bbeac8729130101d43c5a95cbff457e0562133f612063d889": ("HijackLoader", FONTE_HIJACK),
}
FONTE_LUMMA="https://www.cisa.gov/sites/default/files/2025-05/aa25-141b-threat-actors-deploy-lummac2-malware-to-exfiltrate-sensitive-data-from-organizations.pdf"
for _sha in (
    "2f31d00feefe181f2d8b69033b382462ff19c35367753e6906ed80f815a7924f",
    "4d74f8e12ff69318be5eb383b4e56178817e84e83d3607213160276a7328ab5d",
    "325daeb781f3416a383343820064c8e98f2e31753cd71d76a886fe0dbb4fe59a",
    "76e4962b8ccd2e6fd6972d9c3264ccb6738ddb16066588dfcb223222aaa88f3c",
    "7a35008a1a1ae3d093703c3a34a21993409af42eb61161aad1b6ae4afa8bbb70",
    "a9e9d7770ff948bb65c0db24431f75dd934a803181afa22b6b014fac9a162dab",
    "b287c0bc239b434b90eef01bcbd00ff48192b7cbeb540e568b8cdcdc26f90959",
    "ca47c8710c4ffb4908a42bd986b14cddcca39e30bb0b11ed5ca16fe8922a468b",
):
    if len(_sha)==64:IOC[_sha]=("LummaC2",FONTE_LUMMA)
CAMPANHA_PASTAS = ("GuardJava_net5","MSVS_x86","AMDKernel","SysProc_core","API_v1_0_prod",
                   "debug_tool","scheduler_node_v5","appdata","appspace","appspace1")
CAMPANHA_ARQUIVOS = {"pilometa.exe","xpfix.exe","vhandler.exe","asustpapi.dll","proxy256.lock","watcherparam.bak"}
EXTENSOES = {".exe",".dll",".com",".scr",".ps1",".bat",".cmd",".vbs",".js",".hta",".msi",".lock",".bak",".dat",".pdb",".sys"}
PREFS = {"path":"ExclusionPath", "process":"ExclusionProcess", "ext":"ExclusionExtension"}
MAX_ARQUIVOS = 160
MAX_BYTES = 128 * 1024 * 1024
MAX_ARQUIVO = 32 * 1024 * 1024
MAX_ARQUIVO_MANUAL = 256 * 1024 * 1024
MAX_PENDENCIAS = 256

@dataclass(frozen=True)
class Achado:
    """Identidade estável e descrição de evidência, separadas da ação possível."""
    tipo: str
    alvo: str
    risco: str
    titulo: str
    detalhe: str
    acao: str = ""
    dados: dict = field(default_factory=dict, compare=False)

    @property
    def chave(self):
        return json.dumps([self.tipo, self.alvo.casefold()], ensure_ascii=False, separators=(",",":"))

def _json(script):
    """Usa o transporte PowerShell já existente, sem interpolar comandos não confiáveis."""
    from sistema import read_json
    return read_json(script)

ESTADO_PS = r"""
$r=[ordered]@{status=$null;pref=$null;uac=$null;notificacoes=$null;erros=@()}
try{$s=Get-MpComputerStatus -ErrorAction Stop
if($null -eq $s){throw 'Estado não retornado'}
$r.status=$s | Select-Object AMRunningMode,AntivirusEnabled,RealTimeProtectionEnabled,BehaviorMonitorEnabled,IoavProtectionEnabled,IsTamperProtected,AntivirusSignatureAge
}catch{$r.erros+= 'Estado do Defender indisponível: '+$_.Exception.Message}
try{$p=Get-MpPreference -ErrorAction Stop
if($null -eq $p){throw 'Preferências não retornadas'}
$r.pref=[ordered]@{path=@($p.ExclusionPath | Where-Object {$_ -ne $null});process=@($p.ExclusionProcess | Where-Object {$_ -ne $null});ext=@($p.ExclusionExtension | Where-Object {$_ -ne $null})}
}catch{$r.erros+= 'Exclusões indisponíveis: '+$_.Exception.Message}
try{$r.uac=Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' -ErrorAction Stop | Select-Object EnableLUA,ConsentPromptBehaviorAdmin,PromptOnSecureDesktop}catch{$r.erros+='UAC: '+$_.Exception.Message}
try{$p='HKLM:\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Notifications'
if(Test-Path -LiteralPath $p){$r.notificacoes=Get-ItemProperty -LiteralPath $p -ErrorAction Stop | Select-Object DisableNotifications,DisableEnhancedNotifications}else{$r.notificacoes=[ordered]@{DisableNotifications=$null;DisableEnhancedNotifications=$null}}
}catch{$r.erros+='Notificações: '+$_.Exception.Message}
ConvertTo-Json -InputObject $r -Depth 5 -Compress
"""
PERSISTENCIA_PS = r"""
$r=[ordered]@{tarefas=$null;servicos=$null;inicio=$null;processos=$null;wmi=$null;eventos=$null;ameacas=$null;erros=@()}
try{$r.tarefas=@(Get-ScheduledTask -ErrorAction Stop | ForEach-Object {
$t=$_;[ordered]@{nome=[string]$t.TaskName;pasta=[string]$t.TaskPath;estado=[string]$t.State;acoes=@($t.Actions | ForEach-Object {
[ordered]@{exe=[string]$_.Execute;args=[string]$_.Arguments;cwd=[string]$_.WorkingDirectory;classe=[string]$_.CimClass.CimClassName}
})}
})}catch{$r.erros+='Agendador: '+$_.Exception.Message}
try{$r.servicos=@(Get-CimInstance Win32_Service -ErrorAction Stop | Select-Object Name,PathName,StartMode,State)}catch{$r.erros+='Serviços: '+$_.Exception.Message}
try{$r.inicio=@(Get-CimInstance Win32_StartupCommand -ErrorAction Stop | Select-Object Name,Command,Location,User)}catch{$r.erros+='Inicialização: '+$_.Exception.Message}
try{$r.processos=@(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object {$_.ProcessId -ne $PID} | Select-Object Name,ExecutablePath,CommandLine,ProcessId,ParentProcessId,@{n='Criacao';e={if($_.CreationDate){$_.CreationDate.ToUniversalTime().ToString('o')}}})}catch{$r.erros+='Processos: '+$_.Exception.Message}
try{$r.wmi=@(Get-CimInstance -Namespace root/subscription -ClassName CommandLineEventConsumer -ErrorAction Stop | Select-Object Name,ExecutablePath,CommandLineTemplate)
$r.wmi+=@(Get-CimInstance -Namespace root/subscription -ClassName ActiveScriptEventConsumer -ErrorAction Stop | Select-Object Name,ScriptingEngine,ScriptFileName)
}catch{$r.erros+='Assinaturas WMI: '+$_.Exception.Message}
try{$r.ameacas=@(Get-MpThreat -ErrorAction Stop | Where-Object {$_.IsActive -eq $true} | Select-Object ThreatID,ThreatName,IsActive,DidThreatExecute,Resources)}catch{$r.erros+='Ameaças reportadas pelo Defender: '+$_.Exception.Message}
try{$r.eventos=@(Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Windows Defender/Operational';Id=5007;StartTime=(Get-Date).AddDays(-30)} -MaxEvents 100 -ErrorAction Stop | ForEach-Object {
[ordered]@{data=$_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss');id=$_.RecordId;valores=@(([xml]$_.ToXml()).Event.EventData.Data | ForEach-Object {if($_ -is [Xml.XmlElement]){$_.InnerText}else{[string]$_}})}
})}catch{if($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*'){$r.eventos=@()}else{$r.erros+='Eventos do Defender: '+$_.Exception.Message}}
ConvertTo-Json -InputObject $r -Depth 7 -Compress
"""
def estado():
    """Consulta rápida, sem enumerar disco ou processos."""
    r = _json(ESTADO_PS)
    if not isinstance(r,dict) or not isinstance(r.get("erros"),list):
        raise RuntimeError("Resposta de proteção inválida.")
    for k in ("status","pref"):
        if r.get(k) is not None and not isinstance(r[k],dict):raise RuntimeError("Resposta de proteção inválida.")
    if isinstance(r.get("pref"),dict) and any(not isinstance(r["pref"].get(k),list) for k in PREFS):
        raise RuntimeError("Lista de exclusões indisponível ou inválida.")
    if r.get("status") is None and not r["erros"]:r["erros"].append("Estado do Defender indisponível.")
    if r.get("pref") is None and not r["erros"]:r["erros"].append("Exclusões do Defender indisponíveis.")
    return r

def _itens(v):
    return v if isinstance(v,list) else []

def _normal(s):
    return ntpath.normcase(ntpath.normpath(os.path.expandvars(str(s).strip().strip('"'))))

def _raizes():
    return tuple(_normal(os.environ[k]) for k in ("ProgramData","APPDATA","LOCALAPPDATA") if os.environ.get(k))

def _local(p):
    """Restringe leitura de candidatos e correção a caminhos locais absolutos."""
    p=str(p)
    if not re.match(r"^[a-zA-Z]:\\",p) or any(x in p[2:] for x in (":","*","?","\x00")):return False
    if os.name=="nt":
        import ctypes
        fn=ctypes.windll.kernel32.GetDriveTypeW
        fn.argtypes=[ctypes.c_wchar_p];fn.restype=ctypes.c_uint
        if fn(p[:3]) not in (2,3):return False
    return True

def _subpasta(p,rs):
    p=_normal(p)
    return any(p.startswith(r.rstrip("\\")+"\\") for r in rs)

def _amplo(tipo,v):
    """Exclusões amplas continuam sendo riscos, mesmo quando autorizadas."""
    texto=_normal(v)
    if tipo=="path":
        return bool(re.fullmatch(r"[a-z]:\\?",texto) or "*" in v or "?" in v or
                    texto in {_normal(os.environ.get(k,"")) for k in ("SystemRoot","ProgramData","APPDATA","LOCALAPPDATA","USERPROFILE","TEMP")})
    if tipo=="ext":
        return texto.lstrip(".") in {"exe","dll","ps1","bat","cmd","vbs","js","msi","scr","com"} or "*" in v
    return "*" in v or ntpath.basename(texto) in {"powershell.exe","pwsh.exe","cmd.exe","mshta.exe","rundll32.exe","regsvr32.exe","wscript.exe","cscript.exe"}

def achados_estado(r):
    """Distingue redução de cobertura, configuração desconhecida e risco explícito."""
    a=[]
    s=r.get("status")
    if isinstance(s,dict):
        for k,t in (("AntivirusEnabled","Antivírus do Defender"),("RealTimeProtectionEnabled","Proteção em tempo real"),
                    ("BehaviorMonitorEnabled","Monitoramento comportamental"),("IoavProtectionEnabled","Verificação de downloads"),
                    ("IsTamperProtected","Proteção contra adulterações")):
            if s.get(k) is False:
                a.append(Achado("estado",k,"Alto",t+" desativado","Confirme se há outro antivírus ou política gerenciada. Altere pelo painel oficial do Windows.","defender"))
        idade=s.get("AntivirusSignatureAge")
        if type(idade) is int and 7<=idade<4294967295:
            a.append(Achado("estado","definicoes","Atenção","Definições desatualizadas",f"Idade informada: {idade} dias.","defender"))
    u=r.get("uac")
    if isinstance(u,dict):
        for k,t,valor in (("EnableLUA","UAC desativado",0),("ConsentPromptBehaviorAdmin","Elevação sem solicitação",0),("PromptOnSecureDesktop","Área de trabalho segura desativada",0)):
            if type(u.get(k)) is int and u[k]==valor:
                a.append(Achado("estado",k,"Alto" if k!="PromptOnSecureDesktop" else "Atenção",t,
                                f"Política do Windows: {k}={valor}. Não comprova autoria ou invasão; revise as configurações.","uac"))
    n=r.get("notificacoes")
    if isinstance(n,dict):
        for k,t in (("DisableNotifications","Notificações de segurança ocultas"),("DisableEnhancedNotifications","Notificações não críticas ocultas")):
            if type(n.get(k)) is int and n[k]==1:
                a.append(Achado("estado",k,"Alto" if k=="DisableNotifications" else "Atenção",t,
                                f"Política de notificações: {k}=1. Pode ser configuração administrativa.","defender"))
    p=r.get("pref")
    if isinstance(p,dict):
        for k in PREFS:
            for v in _itens(p.get(k)):
                if not isinstance(v,str) or not v:continue
                ampla=_amplo(k,v)
                a.append(Achado("exclusao",k+"|"+v,"Alto" if ampla else "Atenção",
                                "Exclusão ampla do Defender" if ampla else "Exclusão do Defender",
                                ("Reduz a cobertura de uma área ou tipo de arquivo amplo. " if ampla else "Exclusão não implica malware. ")+
                                f"Tipo: {PREFS[k]}\nValor: {v}","exclusao",{"tipo":k,"valor":v}))
    return a

def _comando_path(s):
    """Extrai um caminho estático inicial; nunca interpreta argumentos como código."""
    s=os.path.expandvars(str(s or "").strip())
    m=re.match(r'^"([^"]+)"',s) or re.match(r'^(.+?\.(?:exe|dll|com|scr|ps1|bat|cmd|vbs|js|hta|msi))(?=\s|$)',s,re.I)
    p=m.group(1) if m else s
    return p if _local(p) else ""

# Indícios isolados permanecem consultáveis, mas não contam como alertas de risco.
_REFERENCIA_TEMP = "referência a pasta temporária nos argumentos; não comprova execução"
_CODIFICADO = "PowerShell codificado; formato também utilizado por automações legítimas"
_NOME_CAMPANHA = "nome exato associado a campanha; identidade não confirmada por nome"
_WMI = "consumidor WMI permanente; revisar vínculo e legitimidade"
_INTERPRETADOR_CONTEXTO = "interpretador menciona caminho gravável; alvo de execução não confirmado"
_INDICIOS_FRACOS = {_REFERENCIA_TEMP,_CODIFICADO,_NOME_CAMPANHA,_INTERPRETADOR_CONTEXTO}
_PS = {"powershell","powershell.exe","pwsh","pwsh.exe"}
_INTERPRETADORES = {"mshta","mshta.exe","wscript","wscript.exe","cscript","cscript.exe",
                   "rundll32","rundll32.exe","regsvr32","regsvr32.exe","cmd","cmd.exe"}
_TEMP = re.compile(r"(?i)(?:[\\/]temp(?:[\\/]|\b)|%(?:temp|tmp)%|\$env:(?:temp|tmp)\b)")
_GRAVAVEL = re.compile(r"(?i)(?:[\\/](?:appdata|programdata|temp)(?:[\\/]|\b)|%(?:localappdata|appdata|programdata|temp|tmp)%|\$env:(?:localappdata|appdata|programdata|temp|tmp)\b)")
_REMOTO = re.compile(r"(?i)https?://")
_SCRIPT_GRAVAVEL = re.compile(_GRAVAVEL.pattern+r"[^\r\n]{0,512}?\.(?:exe|dll|com|scr|ps1|bat|cmd|vbs|js|hta|msi)(?=[\s,;'\"\)]|$)",re.I)
_NOMES_CAMPANHA = re.compile(r"(?<![\w.-])(?:"+"|".join(re.escape(n) for n in
    sorted((set(CAMPANHA_PASTAS)-{"appdata"})|CAMPANHA_ARQUIVOS))+r")(?![\w.-])",re.I)
_ENCODED = re.compile(r"(?i)(?<!\S)-([a-z]+)(?=\s|:|$)")

def _risco(sinais):
    return "Atenção" if any(s not in _INDICIOS_FRACOS for s in sinais) else "Revisão"

def _executavel(texto):
    """Identifica o executável inicial, sem interpretar ou executar a linha."""
    s=str(texto or "").strip()
    m=re.match(r'^"([^"]+)"',s) or re.match(r'^(.+?\.(?:exe|dll|com|scr|ps1|bat|cmd|vbs|js|hta|msi))(?=\s|$)',s,re.I)
    return m.group(1) if m else (s.split(None,1)[0] if s else "")

def _decodificar_ps(args):
    """Decodificação passiva e limitada; nunca executa, expande ou baixa conteúdo."""
    texto_args=str(args)
    for m in _ENCODED.finditer(texto_args):
        flag=m.group(1).casefold()
        if flag=="ec" or (flag and "encodedcommand".startswith(flag)):
            valor=re.match(r"""["']?([^\s"']+)""",texto_args[m.end():].lstrip(" \t:"))
            token=valor.group(1) if valor else ""
            if not token or len(token)>65536:return True,None
            try:
                texto=base64.b64decode(token,validate=True).decode("utf-16-le")
                return True,texto if texto and "\x00" not in texto else None
            except (ValueError,UnicodeError):return True,None
    return False,None

def _suspeita(exe, args=""):
    """Diferencia referência, identidade e comportamento; sem lista branca de nomes."""
    caminho=_executavel(exe)
    nome=ntpath.basename(caminho.replace("/","\\")).casefold()
    arg=str(args or "")
    sinais=[]
    if _TEMP.search(ntpath.dirname(caminho)) or re.search(r"(?i)%(?:temp|tmp)%",caminho):
        sinais.append("executável localizado em pasta temporária")
    elif _TEMP.search(arg):
        sinais.append(_REFERENCIA_TEMP)
    ps_contexto=nome in _PS or bool(re.search(r"(?i)\b(?:powershell|pwsh)(?:\.exe)?\b",arg))
    codificado,decodificado=_decodificar_ps(arg) if ps_contexto else (False,None)
    if codificado:
        sinais.append(_CODIFICADO if decodificado is not None else "comando PowerShell codificado não pôde ser inspecionado")
    t=(str(exe)+" "+arg+" "+(decodificado or "")).casefold()
    contexto=arg+" "+(decodificado or "")
    if re.search(r"(?i)(?:add|set)-mppreference",t) and re.search(r"(?i)exclusion(?:path|process|extension)|disablerealtimemonitoring|disablebehaviormonitoring",t):
        sinais.append("comando contém indícios de alteração de exclusões ou proteção do Defender")
    if ps_contexto:
        if re.search(r"(?i)-windowstyle\s+hidden",arg) and (_GRAVAVEL.search(contexto) or _REMOTO.search(contexto)):
            sinais.append("PowerShell oculto com caminho gravável ou conteúdo remoto")
        if _REMOTO.search(contexto) and re.search(r"(?i)\b(?:invoke-expression|iex|start-process|downloadstring|downloadfile)\b",contexto):
            sinais.append("PowerShell combina conteúdo remoto e indícios de execução")
        if _SCRIPT_GRAVAVEL.search(contexto):
            sinais.append("PowerShell referencia arquivo executável ou script em caminho gravável")
    if nome in _INTERPRETADORES:
        if _REMOTO.search(contexto) or _SCRIPT_GRAVAVEL.search(contexto):
            sinais.append("interpretador com conteúdo remoto ou arquivo executável em caminho gravável")
        elif _GRAVAVEL.search(contexto):
            sinais.append(_INTERPRETADOR_CONTEXTO)
    if _NOMES_CAMPANHA.search(t):sinais.append(_NOME_CAMPANHA)
    if _GRAVAVEL.search(caminho) and (nome in {"pilometa.exe","xpfix.exe","vhandler.exe"} or
            re.search(r"(?i)[\\/](?:guardjava_net5|msvs_x86|sysproc_core|scheduler_node_v5)[\\/]",caminho)):
        sinais.append("executável em caminho gravável associado à campanha; confirmar hash")
    return list(dict.fromkeys(sinais))

def _motivo_io(exc):
    """Classifica códigos do Windows sem depender do idioma da mensagem."""
    codigo=getattr(exc,"winerror",None)
    if codigo in (32,33):return "Arquivo bloqueado por outra operação"
    if isinstance(exc,FileNotFoundError) or codigo in (2,3):return "Arquivo não localizado"
    if isinstance(exc,PermissionError) or codigo==5:return "Acesso negado"
    return "Falha de leitura ou consulta"+(f" (código {codigo})" if codigo is not None else "")

def _regular(p,info=None):
    """Preserva a política de caminhos locais; informa por que um candidato não foi lido."""
    def falha(motivo):
        if info is not None:info["motivo"]=motivo
        return None
    if not _local(p):return falha("Caminho não local ou não permitido")
    try:
        st=os.stat(p,follow_symlinks=False)
        if info is not None:info["tamanho"]=st.st_size
        # APPEXECLINK é um alias de pacote, não um binário verificável.
        # Nunca executar, resolver ou abrir seu destino por tentativa.
        if getattr(st,"st_reparse_tag",0)==0x8000001B:
            return falha("Alias de execução do Windows; o destino não foi verificado")
        if getattr(st,"st_file_attributes",0)&0x400 or _normal(os.path.realpath(p))!=_normal(p):
            return falha("Link, redirecionamento ou caminho não verificável")
        if not stat.S_ISREG(st.st_mode):return falha("Não é um arquivo regular")
        return st
    except OSError as exc:return falha(_motivo_io(exc))

def _hash(p,info=None,*,teto=MAX_ARQUIVO,st=None):
    """Leitura por blocos, sem executar o arquivo; tamanho limitado à fotografia inicial."""
    info={} if info is None else info
    st=_regular(p,info) if st is None else st
    if st is None:return None
    info["tamanho"]=st.st_size
    if st.st_size>teto:
        info["motivo"]=f"Acima do limite de {teto//(1024*1024)} MiB por arquivo"
        return None
    try:
        h=hashlib.sha256();restante=st.st_size
        with open(p,"rb") as f:
            inicio=os.fstat(f.fileno())
            if (not stat.S_ISREG(inicio.st_mode) or inicio.st_size!=st.st_size or
                ((inicio.st_dev and inicio.st_ino and st.st_dev and st.st_ino) and
                 (inicio.st_dev,inicio.st_ino)!=(st.st_dev,st.st_ino))):
                info["motivo"]="Arquivo alterado durante a verificação";return None
            while restante:
                b=f.read(min(1024*1024,restante))
                if not b:
                    info["motivo"]="Arquivo alterado durante a verificação";return None
                restante-=len(b);h.update(b)
            if _identidade(os.fstat(f.fileno()))!=_identidade(inicio):
                info["motivo"]="Arquivo alterado durante a verificação";return None
        if _identidade(_regular(p))!=_identidade(st):
            info["motivo"]="Arquivo alterado ou indisponível durante a verificação";return None
        return h.hexdigest()
    except OSError as exc:
        info["motivo"]=_motivo_io(exc);return None

def _filhos(p,limite=40):
    """Somente filhos diretos de diretório local, sem atravessar junctions."""
    if not _local(p):return
    try:
        st=os.stat(p,follow_symlinks=False)
        if not stat.S_ISDIR(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400 or _normal(os.path.realpath(p))!=_normal(p):return
        with os.scandir(p) as it:
            for i,e in enumerate(it):
                if i>=limite:break
                if ntpath.splitext(e.name)[1].lower() in EXTENSOES:yield e.path
    except OSError:return

def _identidade(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns) if st is not None else None

@dataclass(frozen=True)
class PendenciaArquivo:
    caminho: str
    motivo: str
    tamanho: int|None=None

@dataclass(frozen=True)
class ResultadoPendente:
    caminho: str
    pendencia: PendenciaArquivo|None
    achado: Achado|None=None

class ResultadoHashes(tuple):
    """Compatível com o retorno anterior; detalhes somente em memória."""
    def __new__(cls,achados,n,pendencias,omitidas,verificados):
        obj=super().__new__(cls,(achados,n,bool(pendencias or omitidas)))
        obj.pendencias=tuple(pendencias);obj.omitidas=omitidas;obj.verificados=verificados
        return obj

def _achado_hash(p,h,tamanho):
    if h not in IOC:return None
    familia,fonte=IOC[h]
    # A correção existente não remove arquivos acima do limite normal.
    acao="arquivo" if tamanho<=MAX_ARQUIVO and _subpasta(p,_raizes()) else ""
    return Achado("arquivo",p,"Confirmado","Arquivo com hash malicioso conhecido",
                  f"{p}\nSHA-256: {h}\nFamília: {familia}\nFonte: {fonte}",acao,
                  {"sha":h,"tamanho":tamanho})

def _auditar_hashes(candidatos,verificados=None):
    """Orçamento original, prioridade original, sem reabrir candidatos pendentes."""
    achados=[];vistos=set();bytes_=0;contagem=0;sucessos=0;pendencias=[];omitidas=0
    def registrar(p,motivo,tamanho=None):
        nonlocal omitidas
        if len(pendencias)<MAX_PENDENCIAS:pendencias.append(PendenciaArquivo(p,motivo,tamanho))
        else:omitidas+=1
    for p in candidatos:
        k=_normal(p)
        if k in vistos:continue
        vistos.add(k)
        # Não consulta metadados de arquivos posteriores ao limite de quantidade/bytes.
        if contagem>=MAX_ARQUIVOS:
            registrar(p,"Limite de quantidade atingido");continue
        if bytes_>=MAX_BYTES:
            registrar(p,"Orçamento total de leitura atingido");continue
        info={};st=_regular(p,info)
        if st is None:
            registrar(p,info.get("motivo","Arquivo indisponível"),info.get("tamanho"));continue
        if st.st_size>MAX_ARQUIVO:
            registrar(p,"Acima do limite de 32 MiB por arquivo",st.st_size);continue
        if bytes_+st.st_size>MAX_BYTES:
            registrar(p,"Orçamento total de leitura atingido",st.st_size);continue
        bytes_+=st.st_size;contagem+=1
        h=_hash(p,info,st=st)
        if h is None:
            registrar(p,info.get("motivo","Falha de leitura"),st.st_size);continue
        if verificados is not None and k in verificados:
            depois=_regular(p)
            if _identidade(st)==_identidade(depois):verificados[k]=(h,_identidade(st))
            else:
                registrar(p,"Arquivo alterado durante a verificação",st.st_size)
                achado=_achado_hash(p,h,st.st_size)
                if achado:achados.append(achado)
                continue
        sucessos+=1
        achado=_achado_hash(p,h,st.st_size)
        if achado:achados.append(achado)
    return ResultadoHashes(achados,contagem,pendencias,omitidas,sucessos)

def verificar_pendencia(pendencia):
    """Uma leitura local explícita; não reexecuta inventário nem altera configurações."""
    if not isinstance(pendencia,PendenciaArquivo):raise ValueError("Pendência inválida.")
    p=pendencia.caminho;info={}
    h=_hash(p,info,teto=MAX_ARQUIVO_MANUAL)
    if h is None:
        return ResultadoPendente(p,PendenciaArquivo(p,info.get("motivo","Falha de leitura"),info.get("tamanho")))
    return ResultadoPendente(p,None,_achado_hash(p,h,info["tamanho"]))

def persistencia():
    """Consulta tarefas, processos, inicialização, serviços e WMI uma única vez."""
    r=_json(PERSISTENCIA_PS)
    if not isinstance(r,dict) or not isinstance(r.get("erros"),list):raise RuntimeError("Inventário de persistência inválido.")
    return r

REDE_PS=r"""
$r=[ordered]@{perfis=$null;tcp=$null;udp=$null;regras=$null;processos=$null;erros=@()}
try{$r.perfis=@(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop | Select-Object Name,@{n='Enabled';e={[string]$_.Enabled}},@{n='DefaultInboundAction';e={[string]$_.DefaultInboundAction}},@{n='DefaultOutboundAction';e={[string]$_.DefaultOutboundAction}},@{n='NotifyOnListen';e={[string]$_.NotifyOnListen}})}catch{$r.erros+='Firewall: '+$_.Exception.Message}
try{$r.tcp=@(Get-NetTCPConnection -ErrorAction Stop | Where-Object {$_.State -in 'Listen','Established'} | Select-Object -First 300 LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,@{n='State';e={[string]$_.State}})}catch{$r.erros+='TCP: '+$_.Exception.Message}
try{$r.udp=@(Get-NetUDPEndpoint -ErrorAction Stop | Select-Object -First 200 LocalAddress,LocalPort,OwningProcess)}catch{$r.erros+='UDP: '+$_.Exception.Message}
try{$r.processos=@(Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object Name,ExecutablePath,ProcessId)}catch{$r.erros+='Identidade dos processos: '+$_.Exception.Message}
try{$all=@(Get-NetFirewallRule -PolicyStore PersistentStore -Direction Inbound -Action Allow -Enabled True -ErrorAction Stop | Where-Object {[string]$_.Profile -match 'Public|Any'})
if($all.Count -gt 24){$r.erros+='Regras de entrada locais em perfil público: consulta limitada às primeiras 24; use o Firewall para inventário completo.'}
$r.regras=@($all | Select-Object -First 24 | ForEach-Object{
 $t=$_;$p=$t|Get-NetFirewallPortFilter -ErrorAction Stop;$a=$t|Get-NetFirewallApplicationFilter -ErrorAction Stop;$d=$t|Get-NetFirewallAddressFilter -ErrorAction Stop;$svc=$t|Get-NetFirewallServiceFilter -ErrorAction Stop
 [ordered]@{nome=[string]$t.Name;titulo=[string]$t.DisplayName;perfil=[string]$t.Profile;porta=@($p.LocalPort|ForEach-Object{[string]$_});protocolo=[string]$p.Protocol;programa=[string]$a.Program;servico=[string]$svc.Service;remoto=@($d.RemoteAddress|ForEach-Object{[string]$_})}
})}catch{$r.erros+='Regras do Firewall: '+$_.Exception.Message}
ConvertTo-Json -InputObject $r -Depth 6 -Compress
"""
def rede():
    """Inventário de pontos de escuta, conexões e amostra de regras locais; não testa exposição na internet."""
    r=_json(REDE_PS)
    if not isinstance(r,dict) or not isinstance(r.get("erros"),list):raise RuntimeError("Consulta de rede inválida.")
    return r

def achados_rede(r):
    """Uma porta escutando não é sinônimo de estar acessível pela internet."""
    a=[]
    for x in _itens(r.get("perfis")):
        if not isinstance(x,dict):continue
        n=str(x.get("Name") or "")
        if str(x.get("Enabled")).casefold()=="false":
            a.append(Achado("firewall",n+"|desativado","Alto","Perfil do Firewall desativado",n,"firewall"))
        if str(x.get("DefaultInboundAction")).casefold()=="allow":
            a.append(Achado("firewall",n+"|entrada","Alto","Firewall permite entradas por padrão",n,"firewall"))
        if str(x.get("NotifyOnListen")).casefold()=="false":
            a.append(Achado("firewall",n+"|notifica","Atenção","Avisos de entrada do Firewall desativados",n,"firewall"))
    for x in _itens(r.get("regras")):
        if not isinstance(x,dict):continue
        portas=_itens(x.get("porta"));remotos=_itens(x.get("remoto"))
        # Indício de exposição administrativa, não confirmação de acesso via roteador.
        if "Any" in remotos and ("Any" in portas and str(x.get("programa")).casefold()=="any" and str(x.get("servico")).casefold()=="any" or any(p in {"135","139","445","3389","5985","5986"} for p in portas)):
            a.append(Achado("regra",str(x.get("nome")),"Atenção","Regra de entrada ampla em perfil público",
                            f"{x.get('titulo')}\nPerfil: {x.get('perfil')} • Portas: {', '.join(portas)} • Protocolo: {x.get('protocolo')}\nPrograma: {x.get('programa')} • Origem: qualquer\nRevise a necessidade; não confirma exposição externa.","regra",{"regra":x}))
    return a

def resumo_rede(r):
    """Lista portas reais e PID, com caminho quando disponível, sem gravar ou bloquear tráfego."""
    proc={p.get("ProcessId"):p for p in _itens(r.get("processos")) if isinstance(p,dict)}
    linhas=["Conexões e portas locais (amostra). Escuta não prova acesso pela internet; verifique roteador, NAT e Firewall."]
    for x in _itens(r.get("perfis")):
        linhas.append(f"Firewall {x.get('Name')}: {x.get('Enabled')} • Entrada padrão {x.get('DefaultInboundAction')} • Saída padrão {x.get('DefaultOutboundAction')}")
    for grupo in ("tcp","udp"):
        linhas.append("\n"+grupo.upper())
        for x in _itens(r.get(grupo)):
            p=proc.get(x.get("OwningProcess"),{})
            destino=f" → {x.get('RemoteAddress')}:{x.get('RemotePort')}" if x.get("State")=="Established" else ""
            linhas.append(f"{x.get('State', 'Endpoint')} {x.get('LocalAddress')}:{x.get('LocalPort')}{destino} | PID {x.get('OwningProcess')} | {p.get('Name','Não identificado')} | {p.get('ExecutablePath') or 'Caminho indisponível'}")
    linhas.append("\nRegras locais de entrada permitidas em perfil público (até 24):")
    for x in _itens(r.get("regras")):
        linhas.append(f"{x.get('titulo')} | {x.get('perfil')} | {x.get('protocolo')} {x.get('porta')} | {x.get('programa')} | Origem {x.get('remoto')}")
    if r.get("erros"):linhas.append("\nConsulta parcial: "+"; ".join(r["erros"]))
    return "\n".join(linhas)

def _tarefa_achado(t):
    nome=str(t.get("nome") or "");pasta=str(t.get("pasta") or "")
    if not nome or not pasta or t.get("estado")=="Disabled":return None,[]
    sinais=[];candidatos=[];comandos=[]
    for a in _itens(t.get("acoes")):
        if not isinstance(a,dict):continue
        e=str(a.get("exe") or "");args=str(a.get("args") or "")
        p=_comando_path(e)
        if p:candidatos.append(p)
        comandos.append(e+" "+args)
        sinais+=_suspeita(e,args)
    if not sinais:return None,candidatos
    risco=_risco(sinais)
    acao="tarefa" if risco=="Atenção" and not pasta.casefold().startswith("\\microsoft\\") and nome and comandos and any(p for p in candidatos) else ""
    return Achado("tarefa",pasta+nome,risco,"Tarefa agendada a revisar",
                  f"{pasta}{nome}\n"+ "\n".join(dict.fromkeys(sinais))+"\n"+ "\n".join(comandos),
                  acao,{"tarefa":t}),candidatos

class ResultadoAuditoria(tuple):
    """Contrato de quatro campos preservado; revisões efetivamente revalidadas."""
    def __new__(cls,itens,erros,n,eventos,descartadas=(),hashes=None,erros_fontes=None):
        obj=super().__new__(cls,(itens,erros,n,eventos))
        obj.revisoes_descartadas=frozenset(descartadas)
        obj.pendencias=getattr(hashes,"pendencias",())
        obj.omitidas=getattr(hashes,"omitidas",0)
        obj.verificados=getattr(hashes,"verificados",n)
        obj.erros_fontes=tuple(erros if erros_fontes is None else erros_fontes)
        return obj

def _contexto_search(e,processos):
    """Somente o formato conhecido do Windows Search; variantes desconhecidas ficam visíveis."""
    raiz=os.environ.get("SystemRoot");pd=os.environ.get("ProgramData")
    if not raiz or not pd:return None
    filho=ntpath.join(raiz,"System32","SearchProtocolHost.exe")
    pai=ntpath.join(raiz,"System32","SearchIndexer.exe")
    if str(e.get("ExecutablePath") or "").casefold()!=filho.casefold():return None
    cmd=e.get("CommandLine")
    if not isinstance(cmd,str) or len(cmd)>4096:return None
    # Gramática deliberadamente restrita: aspas simples, sem escapes nem sufixos.
    tokens=re.findall(r'"[^"\r\n]*"|[^\s"]+',cmd)
    if len(tokens) not in (9,10) or ' '.join(tokens)!=cmd.strip():return None
    a=[t[1:-1] if t.startswith('"') and t.endswith('"') else t for t in tokens]
    if a[0].casefold()!=filho.casefold():return None
    if not re.fullmatch(r"Global\\UsGthrFltPipeMssGthrPipe(?:[0-9]{1,10}_?|_S-[0-9-]{3,150}_?)",a[1],re.I):return None
    if not re.fullmatch(r"Global\\UsGthrCtrlFltPipeMssGthrPipe(?:[0-9]{1,10}_?|_S-[0-9-]{3,150}_?)",a[2],re.I):return None
    if a[1].casefold().split("mssgthrpipe",1)[-1].rstrip("_")!=a[2].casefold().split("mssgthrpipe",1)[-1].rstrip("_"):return None
    if a[3:7]!=["1","-2147483646",r"Software\Microsoft\Windows Search","Mozilla/4.0 (compatible; MSIE 6.0; Windows NT; MS Search 4.0 Robot)"]:return None
    if a[7].casefold()!=ntpath.join(pd,"Microsoft","Search","Data","Temp","usgthrsvc").casefold():return None
    if a[8:] not in (["DownLevelDaemon"],["DownLevelDaemon","1"]):return None
    pid=e.get("ProcessId");ppid=e.get("ParentProcessId")
    if type(pid) is not int or type(ppid) is not int or min(pid,ppid)<=0 or pid==ppid:return None
    parent=processos.get(ppid)
    if not parent or str(parent.get("ExecutablePath") or "").casefold()!=pai.casefold():return None
    if not isinstance(parent.get("CommandLine"),str) or not parent["CommandLine"]:return None
    if _suspeita(pai,parent["CommandLine"]):return None
    if parent["CommandLine"].casefold() not in (pai.casefold()+" /embedding",
            '"'+pai.casefold()+'" /embedding'):return None
    try:
        if datetime.fromisoformat(parent["Criacao"].replace("Z","+00:00"))>=datetime.fromisoformat(e["Criacao"].replace("Z","+00:00")):return None
    except (KeyError,AttributeError,TypeError,ValueError):return None
    return (filho,pai,e,parent)

def _assinaturas_search(caminhos,identidades):
    """Uma consulta nativa limitada; nunca roda os arquivos examinados."""
    from sistema import ps
    script=_payload({"caminhos":caminhos,"processos":identidades})+r"""
$r=[ordered]@{assinaturas=@();processos=@()}
foreach($p in $v.caminhos){
  $s=Get-AuthenticodeSignature -LiteralPath $p -ErrorAction Stop
  $r.assinaturas+= [ordered]@{caminho=$p;status=[string]$s.Status;subject=[string]$s.SignerCertificate.Subject}
}
foreach($id in $v.processos){
  $p=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$id) -ErrorAction Stop
  if($p){$r.processos+= @($p | Select-Object ExecutablePath,CommandLine,ProcessId,ParentProcessId,@{n='Criacao';e={if($_.CreationDate){$_.CreationDate.ToUniversalTime().ToString('o')}}})}
}
ConvertTo-Json -InputObject $r -Depth 5 -Compress
"""
    return json.loads(ps(script,12).strip().lstrip("\ufeff"))

def _confirmar_search(contextos,verificados):
    """Descarta apenas a heurística isolada, após assinatura, hash e identidade vivos."""
    if not contextos:return set()
    # Limite de duas imagens do sistema e oito processos no total por auditoria.
    elegiveis=[]
    for chave,(filho,pai,e,parent) in contextos[:4]:
        imagens=[verificados.get(_normal(p)) for p in (filho,pai)]
        if all(v and v[0] not in IOC and v[1][2]<=4*1024*1024 for v in imagens):elegiveis.append((chave,filho,pai,e,parent))
    if not elegiveis:return set()
    caminhos=list(dict.fromkeys(p for _,f,pai,_,_ in elegiveis for p in (f,pai)))
    ids=list(dict.fromkeys(x["ProcessId"] for *_,e,parent in elegiveis for x in (e,parent)))
    try:
        if any(_identidade(_regular(p))!=verificados[_normal(p)][1] for p in caminhos):return set()
        r=_assinaturas_search(caminhos,ids)
        assinaturas={x["caminho"].casefold():x for x in r["assinaturas"]}
        sujeitos={"CN=Microsoft Windows, O=Microsoft Corporation, L=Redmond, S=Washington, C=US",
                  "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"}
        for p in caminhos:
            sig=assinaturas.get(p.casefold(),{})
            h,ident=verificados[_normal(p)]
            if sig.get("status")!="Valid" or sig.get("subject") not in sujeitos:return set()
            if _identidade(_regular(p))!=ident or _hash(p)!=h or _identidade(_regular(p))!=ident:return set()
        vivos={x["ProcessId"]:x for x in r["processos"]}
        campos=("ExecutablePath","CommandLine","ProcessId","ParentProcessId","Criacao")
        def igual(x):
            y=vivos.get(x["ProcessId"],{})
            return all(k in y and y[k]==x.get(k) for k in campos)
        return {chave for chave,_,_,e,parent in elegiveis if igual(e) and igual(parent)}
    except Exception:
        # Falha, tempo limite ou formato inesperado não equivalem a legitimidade.
        return set()

def auditar():
    """Análise sob demanda: cobertura parcial e limites são reportados como tais."""
    r=estado();a=achados_estado(r);erros=list(r["erros"]);dados={}
    try:dados=persistencia();erros+=dados["erros"]
    except Exception as exc:erros.append("Persistência indisponível: "+str(exc))
    candidatos=[];candidatos_fortes=[];contextos=[]
    processos={e.get("ProcessId"):e for e in _itens(dados.get("processos")) if isinstance(e,dict) and type(e.get("ProcessId")) is int}
    for t in _itens(dados.get("ameacas")):
        if isinstance(t,dict) and t.get("IsActive") is True:
            a.append(Achado("ameaca",str(t.get("ThreatID")),"Alto","Ameaça ativa reportada pelo Defender",
                            str(t.get("ThreatName") or "Nome não informado")+"\n"+str(t.get("Resources") or ""),"defender"))
    for t in _itens(dados.get("tarefas")):
        if not isinstance(t,dict):continue
        item,ps=_tarefa_achado(t)
        # Priorizar candidatos suspeitos sobre binários comuns do sistema.
        if item:
            a.append(item)
            (candidatos_fortes if item.risco!="Revisão" else candidatos).extend(ps)
        else:candidatos.extend(p for p in ps if _subpasta(p,_raizes()))
    for grupo,nome,cmd in (("servicos","Name","PathName"),("inicio","Name","Command"),
                           ("processos","Name","ExecutablePath"),("wmi","Name","CommandLineTemplate")):
        for e in _itens(dados.get(grupo)):
            if not isinstance(e,dict):continue
            texto=str(e.get(cmd) or e.get("ScriptFileName") or "")
            args=str(e.get("CommandLine") or texto)
            p=_comando_path(texto)
            sinais=_suspeita(texto,args)
            if grupo=="wmi" and (texto or e.get("ScriptingEngine")):
                sinais.append(_WMI)
            if p and (sinais or _subpasta(p,_raizes())):
                (candidatos_fortes if sinais and _risco(sinais)!="Revisão" else candidatos).append(p)
            if sinais:
                alvo=str(e.get(nome) or "Entrada")+" | "+texto
                identidade={"nome":str(e.get(nome) or ""),"texto":texto}
                if grupo=="processos" and type(e.get("ProcessId")) is int:
                    alvo+=f" | PID {e['ProcessId']}"
                    identidade.update(pid=e["ProcessId"],criacao=e.get("Criacao"),comando=e.get("CommandLine"))
                a.append(Achado(grupo,alvo,_risco(sinais),{"servicos":"Serviço a revisar","inicio":"Inicialização a revisar","processos":"Processo a revisar","wmi":"Persistência WMI a revisar"}[grupo],
                                "\n".join(sinais)+"\n"+alvo,dados=identidade))
                if grupo=="processos" and sinais==[_REFERENCIA_TEMP] and dados.get("ameacas")==[] and len(contextos)<4:
                    contexto=_contexto_search(e,processos)
                    if contexto:
                        contextos.append((a[-1].chave,contexto))
                        candidatos.extend(contexto[:2])
    prioritarios=[]
    # Verifica também diretórios vinculados a indicadores e exclusões pontuais.
    for base in _raizes():
        for nome in CAMPANHA_PASTAS:
            prioritarios.extend(_filhos(ntpath.join(base,nome),24))
    pref=r.get("pref")
    if isinstance(pref,dict):
        for v in _itens(pref.get("path")):
            if isinstance(v,str) and not _amplo("path",v):
                p=os.path.expandvars(v)
                if _local(p) and _subpasta(p,_raizes()):
                    if _regular(p):prioritarios.append(p)
                    else:prioritarios.extend(_filhos(p,24))
    verificados={_normal(p):None for _,c in contextos for p in c[:2]}
    hashes=_auditar_hashes(prioritarios+candidatos_fortes+candidatos,verificados)
    encontrados,n,parcial=hashes;a+=encontrados
    erros_fontes=list(erros)
    descartadas=_confirmar_search(contextos,verificados)
    a=[x for x in a if x.chave not in descartadas or x.risco!="Revisão"]
    if parcial:erros.append("Há candidatos não verificados; consulte as pendências.")
    eventos=[]
    for e in _itens(dados.get("eventos")):
        if not isinstance(e,dict):continue
        v="\n".join(str(x) for x in _itens(e.get("valores")))
        if re.search(r"(?i)\\exclusions\\|DisableRealtimeMonitoring|DisableBehaviorMonitoring",v):
            eventos.append(str(e.get("data"))+"\n"+v)
    unicos={x.chave:x for x in a}
    return ResultadoAuditoria(list(unicos.values()),erros,n,eventos,descartadas,hashes,erros_fontes)

def _payload(d):
    """Codifica dados como JSON/base64; nenhuma interpolação de texto em comando."""
    raw=base64.b64encode(json.dumps(d,ensure_ascii=False).encode()).decode("ascii")
    return "$v=ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"+raw+"')));"

def corrigir_exclusao(achado):
    """Remove exatamente a exclusão selecionada, sem tocar nas demais nem burlar política."""
    k=achado.dados.get("tipo");v=achado.dados.get("valor")
    if k not in PREFS or not isinstance(v,str) or not v:raise ValueError("Exclusão inválida.")
    nome=PREFS[k]
    # Parâmetro é um valor literal, não uma expressão de shell.
    comando=_payload({"valor":v})+f"""
$p=Get-MpPreference -ErrorAction Stop; $antes=@($p.{nome})
if($antes -cnotcontains $v.valor){{throw 'Exclusão mudou ou não existe; consulte novamente.'}}
Remove-MpPreference -{nome} @($v.valor) -ErrorAction Stop
$depois=@((Get-MpPreference -ErrorAction Stop).{nome})
ConvertTo-Json -InputObject ([ordered]@{{resta=($depois -contains $v.valor)}}) -Compress
"""
    r=_json(comando)
    if not isinstance(r,dict) or r.get("resta") is not False:raise RuntimeError("Remoção não confirmada; verifique a política do Defender.")
    return "Exclusão selecionada removida e reconsultada."

def corrigir_tarefa(achado):
    """Desabilita apenas a tarefa revisada, com identidade e ações revalidadas; não apaga nem encerra processos."""
    t=achado.dados.get("tarefa")
    if not isinstance(t,dict) or not t.get("nome") or not t.get("pasta") or t["pasta"].casefold().startswith("\\microsoft\\"):
        raise ValueError("Tarefa não elegível para correção automática.")
    atual,_=_tarefa_achado(t)
    if not atual or atual.acao!="tarefa":raise ValueError("Sem evidência suficiente para desabilitar a tarefa.")
    script=_payload(t)+r"""
$alvo=@(Get-ScheduledTask -ErrorAction Stop | Where-Object {$_.TaskName -ceq $v.nome -and $_.TaskPath -ceq $v.pasta})
if($alvo.Count -ne 1){throw 'Identidade da tarefa mudou.'}
$t=$alvo[0];$a=@($t.Actions);$b=@($v.acoes)
if($a.Count -ne $b.Count){throw 'As ações da tarefa mudaram.'}
for($i=0;$i -lt $a.Count;$i++){
 if([string]$a[$i].Execute -cne [string]$b[$i].exe -or [string]$a[$i].Arguments -cne [string]$b[$i].args -or
    [string]$a[$i].WorkingDirectory -cne [string]$b[$i].cwd -or [string]$a[$i].CimClass.CimClassName -cne [string]$b[$i].classe){throw 'A ação da tarefa mudou.'}
}
Disable-ScheduledTask -InputObject $t -ErrorAction Stop | Out-Null
$atual=@(Get-ScheduledTask -ErrorAction Stop | Where-Object {$_.TaskName -ceq $v.nome -and $_.TaskPath -ceq $v.pasta})
ConvertTo-Json -InputObject ([ordered]@{desativada=($atual.Count -eq 1 -and [string]$atual[0].State -eq 'Disabled')}) -Compress
"""
    r=_json(script)
    if not isinstance(r,dict) or r.get("desativada") is not True:raise RuntimeError("Desativação da tarefa não confirmada.")
    return "Tarefa desabilitada; processos já iniciados não foram encerrados."
def corrigir_regra(achado):
    """Desabilita só a regra local escolhida; jamais altera políticas ou fecha portas indiscriminadamente."""
    r=achado.dados.get("regra")
    if not isinstance(r,dict) or not r.get("nome") or not achados_rede({"regras":[r]}):
        raise ValueError("Regra não elegível.")
    script=_payload(r)+r"""
$items=@(Get-NetFirewallRule -PolicyStore PersistentStore -Direction Inbound -Action Allow -Enabled True -ErrorAction Stop | Where-Object {$_.Name -ceq $v.nome})
if($items.Count -ne 1){throw 'Regra local mudou ou não está mais habilitada.'}
$t=$items[0];$p=$t|Get-NetFirewallPortFilter -ErrorAction Stop;$a=$t|Get-NetFirewallApplicationFilter -ErrorAction Stop;$d=$t|Get-NetFirewallAddressFilter -ErrorAction Stop;$svc=$t|Get-NetFirewallServiceFilter -ErrorAction Stop
if([string]$t.Profile -cne [string]$v.perfil -or [string]$t.DisplayName -cne [string]$v.titulo -or
   [string]$p.Protocol -cne [string]$v.protocolo -or [string]$a.Program -cne [string]$v.programa -or [string]$svc.Service -cne [string]$v.servico -or
   ((@($p.LocalPort|Sort-Object) -join '|') -cne (@($v.porta|Sort-Object) -join '|')) -or
   ((@($d.RemoteAddress|Sort-Object) -join '|') -cne (@($v.remoto|Sort-Object) -join '|'))){throw 'A configuração da regra mudou; consulte novamente.'}
Disable-NetFirewallRule -InputObject $t -ErrorAction Stop | Out-Null
$atual=@(Get-NetFirewallRule -PolicyStore PersistentStore -ErrorAction Stop | Where-Object {$_.Name -ceq $v.nome})
ConvertTo-Json -InputObject ([ordered]@{desativada=($atual.Count -eq 1 -and [string]$atual[0].Enabled -eq 'False')}) -Compress
"""
    r=_json(script)
    if not isinstance(r,dict) or r.get("desativada") is not True:raise RuntimeError("Desativação não confirmada.")
    return "Regra local desabilitada. Outras regras, conexões e encaminhamentos do roteador podem permanecer ativos."

def corrigir_arquivo(achado):
    """Exclui exclusivamente um arquivo com hash confirmado, usando o mesmo handle da leitura."""
    import ctypes as c
    from ctypes import wintypes as w
    import msvcrt
    p=achado.alvo; esperado=achado.dados.get("sha")
    if esperado not in IOC or not _local(p) or not _subpasta(p,_raizes()) or _regular(p) is None:
        raise ValueError("Arquivo fora do escopo de remoção segura.")
    k=c.WinDLL("kernel32",use_last_error=True)
    for nome,args,ret in (
        ("CreateFileW",[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE],w.HANDLE),
        ("CloseHandle",[w.HANDLE],w.BOOL),
        ("GetFinalPathNameByHandleW",[w.HANDLE,w.LPWSTR,w.DWORD,w.DWORD],w.DWORD),
        ("SetFileInformationByHandle",[w.HANDLE,c.c_int,c.c_void_p,w.DWORD],w.BOOL)):
        f=getattr(k,nome);f.argtypes=args;f.restype=ret
    # GENERIC_READ|DELETE, FILE_SHARE_READ, OPEN_EXISTING, OPEN_REPARSE_POINT.
    h=k.CreateFileW(p,0x80010000,1,None,3,0x00200000,None)
    if h is None or h==c.c_void_p(-1).value:raise OSError("Arquivo em uso ou sem acesso; não foi removido.")
    try:
        buf=c.create_unicode_buffer(32768);n=k.GetFinalPathNameByHandleW(h,buf,len(buf),0)
        if not 0<n<len(buf) or not buf.value.startswith("\\\\?\\") or _normal(buf.value[4:])!=_normal(p):
            raise RuntimeError("Destino real diferente do arquivo revisado.")
        fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY);h=None
        with os.fdopen(fd,"rb") as arq:
            st=os.fstat(arq.fileno())
            if (not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or getattr(st,"st_file_attributes",0)&0x400 or st.st_size>MAX_ARQUIVO):
                raise RuntimeError("Arquivo especial, vinculado ou acima do limite; nenhuma remoção.")
            digest=hashlib.sha256();total=0
            for b in iter(lambda:arq.read(1024*1024),b""):
                total+=len(b)
                if total>MAX_ARQUIVO:raise RuntimeError("Arquivo alterado durante verificação.")
                digest.update(b)
            if digest.hexdigest()!=esperado:raise RuntimeError("Hash mudou; nenhuma remoção.")
            # FILE_DISPOSITION_INFO informa exclusão somente do objeto cujo hash foi verificado.
            apagar=c.c_ubyte(1)
            if not k.SetFileInformationByHandle(msvcrt.get_osfhandle(arq.fileno()),4,c.byref(apagar),c.sizeof(apagar)):
                raise OSError("O Windows recusou a exclusão segura.")
    finally:
        if h is not None:k.CloseHandle(h)
    if os.path.lexists(p):raise RuntimeError("O arquivo ainda aparece no caminho; remoção não confirmada.")
    return "Arquivo confirmado removido. Verifique mecanismos de persistência e outras ameaças."

def verificar(achado):
    """Revalidação de um achado; não executa o aplicativo nem aplica alterações."""
    if achado.tipo=="arquivo":
        teto=MAX_ARQUIVO_MANUAL if achado.dados.get("tamanho",0)>MAX_ARQUIVO else MAX_ARQUIVO
        h=_hash(achado.alvo,teto=teto)
        return "Hash malicioso ainda corresponde." if h==achado.dados.get("sha") else "Hash não corresponde ou arquivo indisponível; não implica segurança."
    if achado.tipo in ("exclusao","estado"):
        r=estado()
        if r.get("erros"):return "Consulta parcial: "+"; ".join(r["erros"])
        return "Problema permanece." if any(x.chave==achado.chave for x in achados_estado(r)) else "O item não foi encontrado na consulta atual."
    # Reconsulta apenas a fonte relevante, sem varrer hashes ou fontes independentes.
    if achado.tipo=="tarefa":
        t=achado.dados["tarefa"]
        script=_payload(t)+r"""
$x=@(Get-ScheduledTask -ErrorAction Stop | Where-Object {$_.TaskName -ceq $v.nome -and $_.TaskPath -ceq $v.pasta})
ConvertTo-Json -InputObject ([ordered]@{ativo=($x.Count -eq 1 -and [string]$x[0].State -ne 'Disabled')}) -Compress
"""
    elif achado.tipo=="ameaca":
        script=_payload({"id":achado.alvo})+r"""
$x=@(Get-MpThreat -ErrorAction Stop | Where-Object {[string]$_.ThreatID -eq $v.id -and $_.IsActive -eq $true})
ConvertTo-Json -InputObject ([ordered]@{ativo=($x.Count -gt 0)}) -Compress
"""
    elif achado.tipo=="processos":
        d=achado.dados
        if type(d.get("pid")) is not int or not 0<d["pid"]<=4294967295 or not isinstance(d.get("criacao"),str) or not isinstance(d.get("comando"),str):
            return "Identidade ou comando do processo indisponível; reexecute a análise."
        script=_payload(d)+r"""
$x=@(Get-CimInstance Win32_Process -Filter ('ProcessId='+[uint32]$v.pid) -ErrorAction Stop | Where-Object {
$_.CreationDate -and $_.CreationDate.ToUniversalTime().ToString('o') -ceq $v.criacao -and
$_.Name -ceq $v.nome -and [string]$_.ExecutablePath -ceq $v.texto -and [string]$_.CommandLine -ceq $v.comando})
ConvertTo-Json -InputObject ([ordered]@{ativo=($x.Count -eq 1)}) -Compress
"""
    elif achado.tipo in ("firewall","regra"):
        r=rede()
        if r.get("erros"):return "Consulta parcial: "+"; ".join(r["erros"])
        return "Configuração ainda identificada." if any(x.chave==achado.chave for x in achados_rede(r)) else "Configuração não identificada na consulta atual."
    else:
        fonte={
            "servicos":("Get-CimInstance Win32_Service","PathName"),
            "inicio":("Get-CimInstance Win32_StartupCommand","Command"),
            "processos":("Get-CimInstance Win32_Process","ExecutablePath"),
            "wmi":("Get-CimInstance -Namespace root/subscription -ClassName CommandLineEventConsumer","CommandLineTemplate")
        }.get(achado.tipo)
        if achado.tipo=="wmi" or not fonte or not isinstance(achado.dados.get("nome"),str):return "Revalidação específica indisponível; consulte a ferramenta do Windows."
        cmd,campo=fonte
        script=_payload(achado.dados)+f"""
$x=@({cmd} -ErrorAction Stop | Where-Object {{$_.Name -ceq $v.nome -and [string]$_.{campo} -ceq $v.texto}})
ConvertTo-Json -InputObject ([ordered]@{{ativo=($x.Count -gt 0)}}) -Compress
"""
    r=_json(script)
    if not isinstance(r,dict) or type(r.get("ativo")) is not bool:raise RuntimeError("Não foi possível revalidar o item.")
    return "Entrada ainda presente; revise as evidências." if r["ativo"] else "Entrada original não localizada como ativa. Isso não comprova ausência de outras ameaças."

def corrigir(achado):
    """Despesas e mutações restritas ao tipo exato oferecido pela interface."""
    fn={"exclusao":corrigir_exclusao,"tarefa":corrigir_tarefa,"arquivo":corrigir_arquivo,"regra":corrigir_regra}.get(achado.acao)
    if not fn:raise ValueError("Não há correção automática segura para este item.")
    return fn(achado)

def autorizadas(path):
    """Lista local de exclusões aprovadas explicitamente, nunca aprova a lista inicial."""
    try:
        a=json.loads(Path(path).read_text(encoding="utf-8"))
        return {x for x in a if isinstance(x,str)} if isinstance(a,list) else set()
    except (ValueError,OSError):return set()

def salvar_autorizadas(path,a):
    """Grava preferências atomically, sem dados de arquivos ou credenciais."""
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_suffix(".tmp")
    temp.write_text(json.dumps(sorted(a),ensure_ascii=False),encoding="utf-8");temp.replace(p)
