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

def elegivel(d):
    """Exige identidade física, volume único e ausência de indicadores críticos."""
    return (d.get("BusType") in BARRAMENTOS
            and all(d.get(k) is False for k in ("IsBoot","IsSystem","IsOffline","IsReadOnly"))
            and type(d.get("Number")) is int and bool(d.get("UniqueId"))
            and len(d.get("Partitions") or []) == 1)

def candidatos(discos):
    """Lista somente dispositivos removíveis de dados com um volume suportado."""
    rows=[]
    for d in discos:
        if not elegivel(d):continue
        p=d["Partitions"][0]
        letra=p.get("DriveLetter")
        if (isinstance(letra,str) and re.fullmatch("[D-Z]",letra)
                and p.get("FileSystem") in ("NTFS","FAT32","exFAT")
                and all(p.get(k) is False for k in ("IsBoot","IsSystem","IsHidden","IsReadOnly","IsOffline"))
                and isinstance(p.get("VolumePath"),str) and re.fullmatch(r"\\\\\?\\Volume\{[0-9a-fA-F-]{36}\}\\",p["VolumePath"])
                and p.get("UniqueId") and type(p.get("SizeRemaining")) is int and p["SizeRemaining"]>=RESERVA+BLOCO):
            rows.append(dict(p,DiskNumber=d["Number"],DiskUniqueId=d["UniqueId"],BusType=d["BusType"],Model=d.get("Name")))
    return rows

def inventario(discos):
    """Exibe inclusive volumes protegidos; apenas candidatos têm permissão de teste."""
    permitidos=candidatos(discos)
    por_letra={p["DriveLetter"]:p for p in permitidos}
    linhas=[]
    for d in discos:
        for p in d.get("Partitions") or []:
            letra=p.get("DriveLetter")
            if not isinstance(letra,str) or not re.fullmatch("[A-Z]",letra):continue
            alvo=por_letra.get(letra)
            if alvo is not None and alvo["DiskNumber"]==d.get("Number"):motivo=""
            elif letra=="C" or d.get("IsBoot") or d.get("IsSystem"):motivo="Disco do sistema protegido."
            elif d.get("BusType") not in BARRAMENTOS:motivo="Disco interno: somente consulta de saúde."
            elif len(d.get("Partitions") or [])!=1:motivo="Mídia com múltiplas partições."
            else:motivo="Volume protegido, indisponível, sem espaço ou formato não suportado."
            linhas.append((f"{letra}: — {d.get('Name') or 'Disco'}",alvo if not motivo else None,motivo))
    return linhas

def identidade(p):
    """Identifica o alvo por disco, partição e GUID de volume, não só pela letra."""
    return tuple(p.get(k) for k in ("DiskNumber","DiskUniqueId","PartitionNumber","UniqueId","Offset","Size","DriveLetter","VolumePath","BusType","FileSystem"))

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

def revalidar(alvo):
    """Reconsulta o inventário; impede substituição de mídia e pagefile."""
    from consultas_windows import mapa_discos
    encontrados=[p for p in candidatos(mapa_discos()) if identidade(p)==identidade(alvo)]
    if len(encontrados)!=1:raise ValueError("Mídia alterada ou não elegível.")
    letra=alvo["DriveLetter"]
    ativos=read_json("ConvertTo-Json -InputObject @(Get-CimInstance Win32_PageFileUsage | Select-Object Name) -Compress")
    if not isinstance(ativos,list) or any(str(a.get("Name","")).upper().startswith(letra+":") for a in ativos):
        raise ValueError("Unidade em uso pelo sistema.")
    raiz=alvo["VolumePath"]
    # Não segue montagens alternativas ou diretórios fornecidos pelo usuário.
    api=C.WinDLL("kernel32",use_last_error=True)
    api.GetVolumeNameForVolumeMountPointW.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD];api.GetVolumeNameForVolumeMountPointW.restype=W.BOOL
    buf=C.create_unicode_buffer(128)
    if not api.GetVolumeNameForVolumeMountPointW(letra+":\\",buf,len(buf)) or buf.value.casefold()!=raiz.casefold():
        raise ValueError("Identidade da montagem alterada.")
    with os.scandir(raiz) as entries:
        for e in entries:
            if e.name.casefold()=="$recycle.bin" and lixeira_vazia(e):continue
            if not (e.name.casefold()=="system volume information" and e.is_dir(follow_symlinks=False) and not getattr(e.stat(follow_symlinks=False),"st_file_attributes",0)&0x400):
                raise ValueError("A mídia deve estar vazia. Faça backup e remova os arquivos antes de testar.")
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
        if not fn(self.handle,buf,BLOCO,C.byref(n),None) or n.value!=BLOCO:
            raise OSError("Falha de "+("gravação" if gravar else "leitura")+" do bloco.")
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
