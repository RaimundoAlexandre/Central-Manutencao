"""Verificação amostral original. Só volume de mídia vazia, nunca disco físico bruto."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import os
import random
import re
import struct
from capacidade_disco import BARRAMENTOS, volume_guid, revalidar, somente_leitura_volume, confirmar_montagem

AMOSTRAS=576
MARGEM=2**20
MAX_BLOCO=65536
PENDENTE,GRAVADO,VALIDADO,FALHA,RESTAURACAO_FALHOU=range(5)
BUS={"USB":7,"SD":12,"MMC":13}
GET_EXTENTS=0x00560000
GET_NUMBER=0x002D1080
QUERY_PROPERTY=0x002D1400
GET_LENGTH=0x0007405C
LOCK=0x00090018
UNLOCK=0x0009001C

def exigir_alvo(alvo):
    """Complementa o preflight vigente; nunca aceita VHD ou informação ambígua."""
    if (alvo.get("BusType") not in BARRAMENTOS or alvo.get("VhdTeste")
        or not isinstance(alvo.get("DriveLetter"),str) or not re.fullmatch("[D-Z]",alvo["DriveLetter"])
        or not volume_guid(alvo.get("VolumePath"))
        or alvo.get("DiskBootFromDisk") is not False or alvo.get("DiskIsClustered") is not False
        or not alvo.get("DiskPath")
        or any(alvo.get(k) is not False for k in ("IsBoot","IsSystem","IsOffline","DiskIsBoot","DiskIsSystem","DiskIsOffline","DiskIsReadOnly"))
        or any(alvo.get(k) is not False and alvo.get(k) is not None for k in ("IsHidden","IsReadOnly"))
        or alvo.get("VolumeReadOnly") is True):
        raise ValueError("Verificação rápida restrita a USB/SD/MMC físico de dados, identificado e vazio.")
    if (alvo.get("IsHidden") is None or alvo.get("IsReadOnly") is None) and not (
        alvo.get("DiskPartitionStyle")=="MBR" and alvo.get("MbrType") in (7,11,12)
        and alvo.get("OperationalStatus")=="Online" and alvo.get("VolumeReadOnly") is False):
        raise ValueError("Atributos de partição ausentes sem confirmação independente.")
    for k in ("DiskNumber","PartitionNumber","Offset","Size","DiskSize"):
        if type(alvo.get(k)) is not int or not 0<alvo[k]<2**63:
            raise ValueError("Geometria ou identidade da mídia não confirmada.")
    if alvo["Offset"]+alvo["Size"]>alvo["DiskSize"]:
        raise ValueError("Limites da partição inconsistentes.")

def prevalidar_rapido(alvo):
    exigir_alvo(alvo)
    raiz,livre=revalidar(alvo,politica=exigir_alvo)
    if somente_leitura_volume(raiz) is not False:
        raise ValueError("Não foi possível confirmar a permissão de gravação do volume.")
    return raiz,livre

def amostrar(tamanho,bloco,count=AMOSTRAS):
    """Cobertura do intervalo permitido, sem atingir início/fim reservados."""
    if (type(tamanho) is not int or not 0<tamanho<2**63
            or type(bloco) is not int or bloco<4096 or bloco>MAX_BLOCO or bloco&(bloco-1)
            or type(count) is not int or not 1<=count<=AMOSTRAS):
        raise ValueError("Geometria amostral inválida.")
    inicio=(MARGEM+bloco-1)//bloco
    fim=(tamanho-MARGEM)//bloco  # exclusivo
    n=min(count,fim-inicio)
    if n<2:raise ValueError("Volume muito pequeno para verificação amostral.")
    return [(inicio+i*(fim-inicio-1)//(n-1))*bloco for i in range(n)]

def validar_descritores(alvo,ext,numero,device,alinhamento,comprimento):
    """Verifica a identidade e limites no MESMO handle que será bloqueado."""
    exigir_alvo(alvo)
    # Estruturas de Windows x64: DWORD e LARGE_INTEGER com alinhamento de 8 bytes.
    if len(ext)<32 or struct.unpack_from("<I",ext)[0]!=1:
        raise ValueError("Volume com extensão múltipla ou desconhecida.")
    disco,offset,total=struct.unpack_from("<I4xqq",ext,8)
    if (disco,offset,total)!=(alvo["DiskNumber"],alvo["Offset"],alvo["Size"]):
        raise ValueError("A extensão física não corresponde à partição autorizada.")
    if len(numero)<12 or struct.unpack_from("<III",numero)!=(7,disco,alvo["PartitionNumber"]):
        raise ValueError("Número do dispositivo/partição não corresponde ao alvo.")
    if len(device)<36:raise ValueError("Tipo de transporte não confirmado.")
    ver,sz=struct.unpack_from("<II",device)
    if not 36<=ver<=sz<=len(device) or struct.unpack_from("<I",device,28)[0]!=BUS[alvo["BusType"]]:
        raise ValueError("Transporte nativo diferente de USB/SD/MMC autorizado.")
    if len(alinhamento)<28 or len(comprimento)<8:
        raise ValueError("Geometria nativa indisponível.")
    ver,sz,_,_,logico,fisico,desloc=struct.unpack_from("<7I",alinhamento)
    length=struct.unpack_from("<q",comprimento)[0]
    if (not 28<=ver<=sz<=len(alinhamento) or logico not in (512,1024,2048,4096)
        or fisico<logico or fisico>MAX_BLOCO or fisico&(fisico-1) or desloc!=0
        or offset%fisico or length<=0 or length>total or length%logico):
        raise ValueError("Alinhamento ou tamanho nativo incompatível.")
    bloco=max(4096,fisico)
    amostrar(length,bloco)  # verifica limites antes de permitir qualquer escrita
    return length,bloco,fisico

class VolumeDireto:
    """Um handle do volume validado, sem abrir PhysicalDrive, sem dismontagem forçada."""
    def __init__(self,alvo):
        self.alvo=dict(alvo);self.handle=None;self.locked=False;self.permitido=False
        self.length=self.bloco=self.alignment=0
    def __enter__(self):
        exigir_alvo(self.alvo)
        confirmar_montagem(self.alvo["DriveLetter"],self.alvo["VolumePath"])
        api=self.api=C.WinDLL("kernel32",use_last_error=True)
        api.CreateFileW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE]
        api.CreateFileW.restype=W.HANDLE
        api.CloseHandle.argtypes=[W.HANDLE];api.CloseHandle.restype=W.BOOL
        api.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p]
        api.DeviceIoControl.restype=W.BOOL
        for name in ("ReadFile","WriteFile"):
            fn=getattr(api,name);fn.argtypes=[W.HANDLE,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.c_void_p];fn.restype=W.BOOL
        api.SetFilePointerEx.argtypes=[W.HANDLE,C.c_longlong,C.POINTER(C.c_longlong),W.DWORD];api.SetFilePointerEx.restype=W.BOOL
        api.FlushFileBuffers.argtypes=[W.HANDLE];api.FlushFileBuffers.restype=W.BOOL
        # GUID rigorosamente validado, sem barra final: handle de volume, não pasta.
        path=self.alvo["VolumePath"][:-1]
        self.handle=api.CreateFileW(path,0xC0000000,3,None,3,0xA0000000,None)
        if self.handle in (None,C.c_void_p(-1).value):
            self.handle=None;raise C.WinError(C.get_last_error())
        try:
            before=self._geometria()
            try:self._ioctl(LOCK)
            except OSError as e:raise OSError("Não foi possível obter acesso exclusivo. Feche arquivos e janelas do volume.") from e
            self.locked=True
            after=self._geometria()
            if before!=after:raise ValueError("Identidade ou geometria alterada após bloqueio.")
            self.length,self.bloco,self.alignment=after
            self._posicoes=frozenset(amostrar(self.length,self.bloco))
            self.permitido=True
            return self
        except BaseException:
            self.__exit__(None,None,None);raise
    def _ioctl(self,code,entrada=b"",size=0):
        ib=C.create_string_buffer(entrada) if entrada else None
        ob=C.create_string_buffer(size) if size else None
        n=W.DWORD()
        if not self.api.DeviceIoControl(self.handle,code,ib,len(entrada),ob,size,C.byref(n),None):
            raise C.WinError(C.get_last_error())
        if n.value>size:raise OSError("Resposta IOCTL incompatível.")
        return ob.raw[:n.value] if ob is not None else b""
    def _geometria(self):
        return validar_descritores(self.alvo,self._ioctl(GET_EXTENTS,size=32),self._ioctl(GET_NUMBER,size=12),
          self._ioctl(QUERY_PROPERTY,struct.pack("<III",0,0,0),4096),
          self._ioctl(QUERY_PROPERTY,struct.pack("<III",6,0,0),256),self._ioctl(GET_LENGTH,size=8))
    def __exit__(self,*_):
        self.permitido=False
        if self.handle is not None:
            try:
                if self.locked:
                    try:self._ioctl(UNLOCK)
                    except OSError:pass  # fechar o handle também libera o lock
            finally:
                self.api.CloseHandle(self.handle);self.handle=None;self.locked=False
    def _transferir(self,offset,dados=None):
        if not self.permitido or not self.locked or offset not in self._posicoes:
            raise ValueError("Operação fora da região autorizada.")
        if dados is not None and len(dados)!=self.bloco:raise ValueError("Tamanho inválido.")
        storage=C.create_string_buffer(self.bloco+self.alignment)
        ptr=(C.addressof(storage)+self.alignment-1)&~(self.alignment-1)
        if not self.api.SetFilePointerEx(self.handle,offset,None,0):raise C.WinError(C.get_last_error())
        if dados is not None:C.memmove(ptr,dados,self.bloco)
        n=W.DWORD();fn=self.api.ReadFile if dados is None else self.api.WriteFile
        if not fn(self.handle,ptr,self.bloco,C.byref(n),None):raise C.WinError(C.get_last_error())
        if n.value!=self.bloco:raise OSError("Transferência parcial.")
        return C.string_at(ptr,self.bloco) if dados is None else None
    def ler(self,offset):return self._transferir(offset)
    def gravar(self,offset,dados):self._transferir(offset,dados)
    def flush(self):
        if not self.permitido or not self.locked:raise ValueError("Volume não autorizado.")
        if not self.api.FlushFileBuffers(self.handle):raise C.WinError(C.get_last_error())

def testar_amostras(volume,cancelar,progresso,embaralhar=None):
    """Lê todos os originais, grava padrões distintos, relê e restaura em finally.
    Padrões distintos coexistem durante a releitura, detectando aliases entre regiões amostradas.
    Cancelamento só interrompe a prova; jamais interrompe a tentativa de restauração.
    """
    pos=amostrar(volume.length,volume.bloco);n=len(pos)
    ordem=list(range(n));(embaralhar or random.SystemRandom().shuffle)(ordem)
    if sorted(ordem)!=list(range(n)):raise ValueError("Ordem amostral inválida.")
    original={};hashes={};tentados=[];estado=[PENDENTE]*n;done=0;gravados=verificados=restaurados=0
    detalhe=[];erros_rest=[];falha=None;fase="Lendo originais"
    def emitir(fase,incremento=0):
        nonlocal done
        done+=incremento
        try:progresso(fase,done,5*n,tuple(estado))
        except Exception:pass  # uma falha da interface não interrompe a prova/restauração
    def registrar(i,exc):
        nonlocal falha
        falha=fase;estado[i]=FALHA;detalhe.append(str(exc))
    try:
        for i in ordem:
            if cancelar.is_set():break
            try:
                b=volume.ler(pos[i])
                if len(b)!=volume.bloco:raise OSError("Leitura parcial do original.")
                original[i]=b
            except Exception as exc:registrar(i,exc);break
            emitir(fase,1)
        if len(original)==n and not cancelar.is_set():
            fase="Gravando amostras"
            for i in ordem:
                if cancelar.is_set():break
                # Diferencia o bloco mesmo se o gerador aleatório fosse determinístico.
                b=struct.pack("<Q",i)+os.urandom(volume.bloco-8)
                hashes[i]=hashlib.sha256(b).digest()
                tentados.append(i)  # falha parcial também exige restauração
                try:volume.gravar(pos[i],b)
                except Exception as exc:registrar(i,exc);break
                gravados+=1;estado[i]=GRAVADO;emitir(fase,1)
            if tentados:
                try:volume.flush()
                except Exception as exc:registrar(tentados[-1],exc)
            if gravados==n and not falha and not cancelar.is_set():
                fase="Relendo amostras"
                for i in ordem:
                    if cancelar.is_set():break
                    try:
                        b=volume.ler(pos[i])
                        if len(b)!=volume.bloco or hashlib.sha256(b).digest()!=hashes[i]:
                            raise OSError("Dados divergentes na releitura.")
                    except Exception as exc:registrar(i,exc)
                    else:verificados+=1;estado[i]=VALIDADO
                    emitir(fase,1)
    finally:
        if tentados:
            # Nunca depender da UI para concluir restauração: callbacks suprimidos aqui.
            for i in reversed(tentados):
                try:volume.gravar(pos[i],original[i]);restaurados+=1
                except Exception:erros_rest.append(i);estado[i]=RESTAURACAO_FALHOU
                try:emitir("Restaurando originais",1)
                except Exception:pass
            try:volume.flush()
            except Exception:
                erros_rest.extend(tentados)
                for i in tentados:estado[i]=RESTAURACAO_FALHOU
            # Também reler originais dos pontos não escritos: aliases podem atingi-los.
            for i,b in original.items():
                try:
                    if volume.ler(pos[i])!=b:raise OSError("Restauração divergente.")
                except Exception:erros_rest.append(i);estado[i]=RESTAURACAO_FALHOU
                try:emitir("Conferindo restauração",1)
                except Exception:pass
    return dict(amostras=n,bloco=volume.bloco,gravados=gravados,verificados=verificados,
                restaurados=restaurados,erros_restauracao=len(set(erros_rest)),
                falha=falha,cancelado=cancelar.is_set(),estados=tuple(estado),
                detalhe="; ".join(detalhe[:3]),comprimento=volume.length)

def verificar_rapido(alvo,cancelar,progresso):
    if cancelar.is_set():raise ValueError("Teste cancelado antes de abrir o volume.")
    prevalidar_rapido(alvo)
    if cancelar.is_set():raise ValueError("Teste cancelado antes de abrir o volume.")
    with VolumeDireto(alvo) as volume:
        return testar_amostras(volume,cancelar,progresso)
