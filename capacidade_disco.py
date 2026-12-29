"""Verifica espaço de armazenamento em mídia USB vazia, sem acesso bruto.
Um teste de escrita em mídia fraudulenta pode corromper até dados fora do
arquivo de teste; por isso exigimos mídia vazia e confirmação de backup.
"""
import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack, contextmanager
import hashlib
import os
import re
import shutil
import uuid
from sistema import read_json

BLOCO = 4 * 2**20
ARQUIVO = 256 * BLOCO
RESERVA = 64 * 2**20
BARRAMENTOS = ("USB", "SD", "MMC")

def volume_guid(raiz):
    """Reconhece exatamente um caminho de volume nativo, nunca uma pasta/atalho."""
    return isinstance(raiz,str) and bool(re.fullmatch(re.escape("\\\\?\\Volume{")+r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"+re.escape("}\\"),raiz))

def somente_leitura_volume(raiz):
    """Consulta independente; erro ou ausência de GUID mantém estado desconhecido."""
    if not volume_guid(raiz):return None
    try:
        fn=C.WinDLL("kernel32",use_last_error=True).GetVolumeInformationW
        fn.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD,C.POINTER(W.DWORD),C.POINTER(W.DWORD),C.POINTER(W.DWORD),W.LPWSTR,W.DWORD]
        fn.restype=W.BOOL
        flags=W.DWORD()
        if fn(raiz,None,0,None,None,C.byref(flags),None,0):
            return bool(flags.value & 0x00080000)  # FILE_READ_ONLY_VOLUME
    except (AttributeError,OSError):pass
    return None

def mbr_comum(d,p):
    """Atributos ausentes são resolvíveis só em partição MBR de dados montada."""
    return (d.get("PartitionStyle")=="MBR" and p.get("MbrType") in (7,11,12)
            and p.get("OperationalStatus")=="Online" and volume_guid(p.get("VolumePath")))

def particao_segura(d,p):
    if any(p.get(k) is not False for k in ("IsBoot","IsSystem","IsOffline")):return False
    if p.get("IsHidden") is False and p.get("IsReadOnly") is False:
        return p.get("VolumeReadOnly") is not True
    return (mbr_comum(d,p) and (p.get("IsHidden") is False or p.get("IsHidden") is None)
            and (p.get("IsReadOnly") is False or p.get("IsReadOnly") is None) and p.get("VolumeReadOnly") is False)

def caminho_vhd_teste():
    """Opt-in apenas para imagem descartável na raiz de uma unidade não-sistema."""
    caminho=os.environ.get("WINOPTIMUS_TEST_VHD","")
    return caminho if re.fullmatch(r"[D-Z]:\\WinOptimusTeste\.vhdx",caminho,re.I) else None

def tipo_vhd(d):
    return re.sub(r"[ _-]","",str(d.get("BusType") or "")).casefold()=="filebackedvirtual"

def marcar_vhd_teste(discos):
    """Associa a imagem montada ao disco e ao USB anfitrião; falha fechada."""
    for d in discos:d.pop("VhdTeste",None)
    caminho=caminho_vhd_teste()
    if not caminho:return
    letra=caminho[0].upper()
    hosts=[(d,p) for d in discos if d.get("BusType")=="USB"
           for p in d.get("Partitions",[]) if p.get("DriveLetter")==letra
           and not motivo(d,p) and d.get("BootFromDisk") is False and d.get("IsClustered") is False]
    if len(hosts)!=1:return
    host,p=hosts[0]
    if str(p.get("FileSystem")).upper()!="NTFS":return
    try:
        # O caminho tem formato estritamente validado, sem caracteres de script.
        prova=read_json(
            "$i=Get-DiskImage -ImagePath '"+caminho+"' -ErrorAction Stop;"
            "if($i.Attached -ne $true){throw 'Imagem nao montada'};"
            "$d=@($i | Get-Disk -ErrorAction Stop);if($d.Count -ne 1){throw 'Imagem ambigua'};"
            "[ordered]@{ImagePath=$i.ImagePath;Number=$d[0].Number;Path=$d[0].Path;UniqueId=$d[0].UniqueId}|ConvertTo-Json -Compress"
        )
    except Exception:return
    if not isinstance(prova,dict) or str(prova.get("ImagePath") or "").casefold()!=caminho.casefold():return
    virtuais=[d for d in discos if tipo_vhd(d) and d.get("Number")!=host.get("Number")
              and d.get("Number")==prova.get("Number") and d.get("Path") and d["Path"]==prova.get("Path")
              and d.get("UniqueId")==prova.get("UniqueId")]
    if len(virtuais)!=1:return
    virtuais[0]["VhdTeste"]={"ImagePath":caminho,"HostLetter":letra,"HostVolume":p["VolumePath"],
                            "HostNumber":host["Number"],"HostPath":host.get("Path"),
                            "HostUniqueId":host.get("UniqueId"),"HostSize":host.get("Size"),
                            "HostPartition":p.get("PartitionNumber"),"HostOffset":p.get("Offset"),
                            "HostPartitionSize":p.get("Size"),"HostPartitionUniqueId":p.get("UniqueId")}

def motivo(d,p):
    """Mostra a condição bloqueadora real; flags desconhecidas não autorizam escrita."""
    letra=p.get("DriveLetter")
    if letra=="C" or d.get("IsBoot") or d.get("IsSystem"):return "Disco do sistema protegido."
    if d.get("BusType") not in BARRAMENTOS:
        prova=d.get("VhdTeste")
        caminho=caminho_vhd_teste()
        if not (tipo_vhd(d) and caminho and isinstance(prova,dict) and prova.get("ImagePath")==caminho
                and d.get("BootFromDisk") is False and d.get("IsClustered") is False):
            return "Disco virtual não autorizado: somente consulta de saúde." if tipo_vhd(d) else "Disco interno: somente consulta de saúde."
    if any(d.get(k) is not False for k in ("IsBoot","IsSystem","IsOffline","IsReadOnly")):return "Estado do disco protegido ou não confirmado."
    if type(d.get("Number")) is not int or not (d.get("Path") or d.get("UniqueId")):return "Identidade física indisponível."
    partes=d.get("Partitions") or []
    # MSR GPT é uma reserva conhecida, sem volume ou dados do usuário.
    dados=[q for q in partes if not (str(q.get("GptType")).upper()=="{E3C9E316-0B5C-4DB8-817D-F92DF00215AE}" and not q.get("DriveLetter"))]
    if len(dados)!=1 or dados[0]!=p:return "Mídia com múltiplas partições."
    if not isinstance(letra,str) or not re.fullmatch("[D-Z]",letra):return "Volume sem letra elegível."
    fs=str(p.get("FileSystem") or "").upper()
    if fs not in ("NTFS","FAT32","EXFAT"):return "Formate a mídia em NTFS, FAT32 ou exFAT antes de testar."
    if not particao_segura(d,p):return "Estado da partição protegido ou não confirmado."
    if not volume_guid(p.get("VolumePath")):return "Identidade de montagem indisponível."
    if not (p.get("UniqueId") or d.get("Path")):return "Identidade da partição indisponível."
    if type(p.get("SizeRemaining")) is not int or p["SizeRemaining"]<RESERVA+BLOCO:return "Espaço livre insuficiente."
    return ""

def elegivel(d):
    """Há um volume testável sem comprometer as proteções."""
    return any(not motivo(d,p) for p in d.get("Partitions",[]))

def candidatos(discos):
    """Lista somente mídias removíveis de dados com identidade verificável."""
    rows=[]
    for d in discos:
        for p in d.get("Partitions",[]):
            if not motivo(d,p):
                row=dict(p,DiskNumber=d["Number"],DiskUniqueId=d.get("UniqueId"),DiskPath=d.get("Path"),DiskSize=d.get("Size"),BusType=d["BusType"],Model=d.get("Name"),DiskBootFromDisk=d.get("BootFromDisk"),DiskIsClustered=d.get("IsClustered"),DiskPartitionStyle=d.get("PartitionStyle"),DiskIsBoot=d.get("IsBoot"),DiskIsSystem=d.get("IsSystem"),DiskIsOffline=d.get("IsOffline"),DiskIsReadOnly=d.get("IsReadOnly"))
                if d.get("VhdTeste"):row["VhdTeste"]=d["VhdTeste"]
                rows.append(row)
    return rows

def inventario(discos):
    """Exibe a razão específica de cada bloqueio em vez de proteção genérica."""
    permitidos={(p["DiskNumber"],p["DriveLetter"]):p for p in candidatos(discos)}
    linhas=[]
    for d in discos:
        for p in d.get("Partitions") or []:
            letra=p.get("DriveLetter")
            if not isinstance(letra,str) or not re.fullmatch("[A-Z]",letra):continue
            razao=motivo(d,p)
            linhas.append((f"{letra}: — {d.get('Name') or 'Disco'}",permitidos.get((d.get("Number"),letra)),razao))
    return linhas

def identidade(p):
    """Identifica disco, geometria e GUID, não somente a letra ou nome genérico."""
    return tuple(p.get(k) for k in ("DiskNumber","DiskUniqueId","DiskPath","DiskSize","PartitionNumber","UniqueId","Offset","Size","DriveLetter","VolumePath","BusType","FileSystem","VhdTeste"))

def lixeira_vazia(entrada):
    """Aceita somente pastas SID e desktop.ini de sistema, sem dados excluídos.
    Qualquer erro de acesso, reparse point ou arquivo desconhecido bloqueia.
    """
    if not entrada.is_dir(follow_symlinks=False) or getattr(entrada.stat(follow_symlinks=False),"st_file_attributes",0)&0x400:return False
    with os.scandir(entrada.path) as entradas:
        for sid in entradas:
            if not re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+",sid.name,re.I):return False
            if not sid.is_dir(follow_symlinks=False) or getattr(sid.stat(follow_symlinks=False),"st_file_attributes",0)&0x400:return False
            with os.scandir(sid.path) as arquivos:
                for arq in arquivos:
                    info=arq.stat(follow_symlinks=False);attr=getattr(info,"st_file_attributes",0)
                    if not (arq.name.casefold()=="desktop.ini" and arq.is_file(follow_symlinks=False)
                            and (attr&6)==6 and not attr&0x400 and info.st_size<=65536):return False
    return True

def confirmar_montagem(letra,raiz):
    if not volume_guid(raiz):raise ValueError("Identidade de montagem indisponível.")
    api=C.WinDLL("kernel32",use_last_error=True)
    api.GetVolumeNameForVolumeMountPointW.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD];api.GetVolumeNameForVolumeMountPointW.restype=W.BOOL
    buf=C.create_unicode_buffer(128)
    if not api.GetVolumeNameForVolumeMountPointW(letra+":\\",buf,len(buf)) or buf.value.casefold()!=raiz.casefold():
        raise ValueError("Identidade da montagem alterada.")

def conferir_pasta_vazia(raiz,imagem=None,permitir=None):
    """Para o USB anfitrião, permite somente a imagem de teste e metadados do sistema."""
    achou=False
    with os.scandir(raiz) as entries:
        for e in entries:
            if imagem and e.name.casefold()==imagem.casefold():
                info=os.stat(e.path,follow_symlinks=False)
                if not e.is_file(follow_symlinks=False) or getattr(info,"st_file_attributes",0)&0x400 or info.st_nlink!=1:
                    raise ValueError("Imagem de teste não é um arquivo exclusivo normal.")
                achou=True;continue
            if e.name.casefold()=="$recycle.bin" and lixeira_vazia(e):continue
            if permitir is not None and permitir(e):continue
            if not (e.name.casefold()=="system volume information" and e.is_dir(follow_symlinks=False) and not getattr(e.stat(follow_symlinks=False),"st_file_attributes",0)&0x400):
                raise ValueError("A mídia deve estar vazia. Item encontrado: "+e.name+". Faça backup e remova os arquivos antes de testar.")
    if imagem and not achou:raise ValueError("Imagem de teste indisponível no USB autorizado.")

def revalidar(alvo,politica=None,verificar_raiz=None):
    """Reconsulta o inventário; impede substituição de mídia e pagefile."""
    from consultas_windows import mapa_discos
    encontrados=[p for p in candidatos(mapa_discos()) if identidade(p)==identidade(alvo)]
    if len(encontrados)!=1:raise ValueError("Mídia alterada ou não elegível.")
    if politica:politica(encontrados[0])
    letra=alvo["DriveLetter"]
    prova=alvo.get("VhdTeste")
    letras=[letra]+([prova["HostLetter"]] if prova else [])
    ativos=read_json("ConvertTo-Json -InputObject @(Get-CimInstance Win32_PageFileUsage | Select-Object Name) -Compress")
    if not isinstance(ativos,list) or any(str(a.get("Name","")).upper().startswith(l+":") for a in ativos for l in letras):
        raise ValueError("Unidade em uso pelo sistema.")
    raiz=alvo["VolumePath"]
    confirmar_montagem(letra,raiz)
    (verificar_raiz or conferir_pasta_vazia)(raiz)
    if prova:
        confirmar_montagem(prova["HostLetter"],prova["HostVolume"])
        conferir_pasta_vazia(prova["HostVolume"],"WinOptimusTeste.vhdx")
    return raiz,shutil.disk_usage(raiz).free

class ArquivoDireto:
    """Arquivo novo, exclusivo, sem cache do Windows, removido ao fechar o handle."""
    def __init__(self,raiz):
        api=C.WinDLL("kernel32",use_last_error=True);self.api=api
        api.CreateFileW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE]
        api.CreateFileW.restype=W.HANDLE
        for nome in ("ReadFile","WriteFile"):
            fn=getattr(api,nome);fn.argtypes=[W.HANDLE,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p];fn.restype=W.BOOL
        api.CloseHandle.argtypes=[W.HANDLE];api.CloseHandle.restype=W.BOOL
        api.FlushFileBuffers.argtypes=[W.HANDLE];api.FlushFileBuffers.restype=W.BOOL
        api.SetFilePointerEx.argtypes=[W.HANDLE,C.c_longlong,C.POINTER(C.c_longlong),W.DWORD];api.SetFilePointerEx.restype=W.BOOL
        self.handle=api.CreateFileW(raiz+"WinOptimus-teste-"+uuid.uuid4().hex+".tmp",0xC0010000,0,None,1,0xA4000000,None)
        if self.handle==C.c_void_p(-1).value:raise C.WinError(C.get_last_error())
    def __enter__(self):return self
    def __exit__(self,*_):self.api.CloseHandle(self.handle)
    def transferir(self,buf,gravar):
        """Transfere um bloco inteiro; falhas/parciais nunca contam como aprovadas."""
        n=W.DWORD();fn=self.api.WriteFile if gravar else self.api.ReadFile
        if not fn(self.handle,buf,BLOCO,C.byref(n),None):
            raise C.WinError(C.get_last_error())
        if n.value!=BLOCO:raise OSError("Transferência parcial de "+("gravação" if gravar else "leitura")+" do bloco.")
    def preparar_leitura(self):
        if not self.api.FlushFileBuffers(self.handle) or not self.api.SetFilePointerEx(self.handle,0,None,0):
            raise OSError("Não foi possível sincronizar/reler os dados.")

def testar_blocos(raiz,livre,cancelar,progresso,abrir=ArquivoDireto):
    """Escreve todos os blocos distintos antes da releitura, detectando sobreposição.
    Retorna cobertura real do espaço livre testado, nunca certifica a marca.
    O contexto fecha somente handles criados nesta execução inclusive em falhas.
    """
    total=max(0,(livre-RESERVA)//BLOCO)
    if not total:raise ValueError("Espaço livre insuficiente.")
    # Limite de handles e memória; excedentes não são anunciados como testados.
    total=min(total,4096*(ARQUIVO//BLOCO))
    storage=C.create_string_buffer(BLOCO+65536)
    buf=(C.addressof(storage)+65535)&~65535
    hashes=[];gravados=verificados=0;erro=None
    with ExitStack() as stack:
        arquivos=[]
        try:
            for i in range(total):
                if cancelar.is_set():break
                if i%(ARQUIVO//BLOCO)==0:arquivos.append(stack.enter_context(abrir(raiz)))
                dados=os.urandom(BLOCO);C.memmove(buf,dados,BLOCO)
                arquivos[-1].transferir(buf,True)
                hashes.append(hashlib.sha256(dados).digest());gravados+=1
                if gravados==total or gravados%16==0:progresso("Gravando",gravados,0,total,None)
            if gravados==total and not cancelar.is_set():
                for i in range(total):
                    if cancelar.is_set():break
                    f=arquivos[i//(ARQUIVO//BLOCO)]
                    if i%(ARQUIVO//BLOCO)==0:f.preparar_leitura()
                    f.transferir(buf,False)
                    if hashlib.sha256(C.string_at(buf,BLOCO)).digest()!=hashes[i]:
                        erro=i;break
                    verificados+=1
                    if verificados==total or verificados%16==0:progresso("Validando",gravados,verificados,total,None)
        except OSError as e:
            erro=min(gravados if gravados<total else verificados,total-1)
            detalhe=str(e)
        else:detalhe="Dados divergentes na releitura." if erro is not None else ""
        progresso("Finalizando",gravados,verificados,total,erro)
    return dict(total=total,gravados=gravados,verificados=verificados,erro=erro,detalhe=detalhe,cancelado=cancelar.is_set(),livre=livre)

def verificar(alvo,cancelar,progresso):
    """Revalida o alvo capturado após consentimento, sem abrir disco bruto."""
    raiz,livre=revalidar(alvo)
    return testar_blocos(raiz,livre,cancelar,progresso)
