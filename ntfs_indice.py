"""Acesso somente leitura à MFT e ao USN Journal existentes no NTFS.

Não cria/ativa o diário, não altera configurações, não usa driver próprio.
Referências: MS Learn (FSCTL_ENUM_USN_DATA, FSCTL_QUERY_USN_JOURNAL,
FSCTL_READ_USN_JOURNAL, USN_RECORD_V2, OpenFileById).
"""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
from dataclasses import dataclass
import os
import re
import stat
import struct
from pathlib import Path

ENUM = 0x000900B3
QUERY = 0x000900F4
READ = 0x000900BB
EOF = 38
DIR = 0x10
REPARSE = 0x400
# Segurança e hardlinks continuam conservadores; reparse pode ser reconciliado por caminho.
STRUCTURAL = 0x100 | 0x200 | 0x800 | 0x1000 | 0x2000 | 0x10000 | 0x100000
UNSAFE_FILE = 0x800 | 0x10000
REPARSE_CHANGE = 0x100000
SHORTCUT_EXTENSIONS = (".lnk", ".url")
CLOSE = 0x80000000
EXCLUDED = {"system volume information", "$recycle.bin"}
INVALID = c.c_void_p(-1).value
MAX_DIRS = 200_000
MAX_CHANGES = 20_000
MAX_PREVIEW_RECORDS = 5_000_000

class Unsupported(RuntimeError):
    """Sem garantia de cobertura: usar o índice convencional."""

@dataclass(frozen=True)
class Record:
    ref: int
    parent: int
    usn: int
    reason: int
    attrs: int
    name: str

@dataclass(frozen=True)
class Checkpoint:
    journal: int
    first: int
    next: int
    lowest: int

def records(data):
    """Valida comprimentos, versão e UTF-16; nunca aceita registros parciais."""
    if len(data) < 8:
        raise Unsupported("Buffer USN incompleto")
    pos = 8
    while pos < len(data):
        if len(data)-pos < 60:
            raise Unsupported("Registro USN truncado")
        length, major, minor, ref, parent, usn, _, reason, _, _, attrs, nlen, noff = struct.unpack_from("<IHHQQqqIIIIHH",data,pos)
        if major != 2 or minor != 0 or length < 60 or length%8 or pos+length>len(data):
            raise Unsupported("Formato USN não suportado")
        if not nlen or nlen%2 or noff<60 or noff+nlen>length:
            raise Unsupported("Nome USN inválido")
        try:
            name=data[pos+noff:pos+noff+nlen].decode("utf-16-le",errors="strict")
        except UnicodeError as exc:
            raise Unsupported("Nome USN inválido") from exc
        if name in ("", "..") or any(x in name for x in ("\\","/",":","\x00")):
            raise Unsupported("Nome USN fora do formato esperado")
        yield Record(ref,parent,usn,reason,attrs,name)
        pos+=length

def require_ntfs(root):
    """Confirma NTFS local sem abrir o volume nem consultar/criar o diário."""
    root=str(root)
    if os.name!="nt" or not re.fullmatch(r"[A-Za-z]:\\",root):
        raise Unsupported("Unidade NTFS local necessária")
    k=c.WinDLL("kernel32",use_last_error=True)
    k.GetVolumeInformationW.argtypes=[w.LPCWSTR,w.LPWSTR,w.DWORD,c.POINTER(w.DWORD),c.POINTER(w.DWORD),c.POINTER(w.DWORD),w.LPWSTR,w.DWORD]
    k.GetVolumeInformationW.restype=w.BOOL
    fs=c.create_unicode_buffer(32)
    if not k.GetVolumeInformationW(root,None,0,None,None,None,fs,len(fs)) or fs.value.upper()!="NTFS":
        raise Unsupported("Sistema de arquivos diferente de NTFS")
    return k


class Volume:
    def __init__(self,root):
        self.root=str(root)
        k=self.k=require_ntfs(root)
        k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE]
        k.CreateFileW.restype=w.HANDLE
        k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
        k.DeviceIoControl.argtypes=[w.HANDLE,w.DWORD,c.c_void_p,w.DWORD,c.c_void_p,w.DWORD,c.POINTER(w.DWORD),c.c_void_p]
        k.DeviceIoControl.restype=w.BOOL
        self.handle=k.CreateFileW("\\\\.\\"+self.root[:2],0x80000000,7,None,3,0,None)
        if self.handle in (None,INVALID):
            raise OSError(c.get_last_error(),"Não foi possível consultar o volume")
        self.buffer=c.create_string_buffer(256*1024)

    def close(self):
        if self.handle not in (None,INVALID):
            self.k.CloseHandle(self.handle);self.handle=None

    def control(self,code,payload=b"",eof=False):
        used=w.DWORD()
        source=c.create_string_buffer(payload) if payload else None
        if not self.k.DeviceIoControl(self.handle,code,source,len(payload),self.buffer,len(self.buffer),c.byref(used),None):
            error=c.get_last_error()
            if eof and error==EOF:return None
            raise OSError(error,"Consulta NTFS indisponível")
        return self.buffer.raw[:used.value]

    def checkpoint(self):
        data=self.control(QUERY)
        if len(data)<56:raise Unsupported("Cabeçalho do diário incompleto")
        journal,first,next_usn,lowest,_,_,_=struct.unpack_from("<QqqqqQQ",data)
        if not 0<=first<=next_usn or lowest<0 or lowest>next_usn:
            raise Unsupported("Limites USN inválidos")
        return Checkpoint(journal,first,next_usn,lowest)

    def enumerate(self,stop):
        cursor=0
        while not stop.is_set():
            data=self.control(ENUM,struct.pack("<Qqq",cursor,0,2**63-1),eof=True)
            if data is None:return
            if len(data)<8:raise Unsupported("Cursor MFT inválido")
            nxt=struct.unpack_from("<Q",data)[0]
            if nxt<=cursor:raise Unsupported("Cursor MFT não avançou")
            for entry in records(data):
                if stop.is_set():return
                yield entry
            cursor=nxt

    def changes(self,start,stop):
        current=self.checkpoint()
        if start.journal!=current.journal or not max(current.first,current.lowest)<=start.next<=current.next:
            raise Unsupported("Diário recriado ou histórico descartado")
        cursor=start.next
        out=[]
        while cursor<current.next:
            if stop.is_set():raise InterruptedError()
            payload=struct.pack("<qIIQQQ",cursor,0xffffffff,0,0,0,current.journal)
            data=self.control(READ,payload)
            if len(data)<8:raise Unsupported("Cursor do diário inválido")
            nxt=struct.unpack_from("<q",data)[0]
            if nxt<=cursor:raise Unsupported("Diário não avançou")
            for entry in records(data):
                if entry.usn<cursor:raise Unsupported("Registro fora do intervalo USN")
                if entry.usn>=current.next:break
                if len(out)>=MAX_CHANGES:raise Unsupported("Muitas alterações acumuladas")
                out.append(entry)
            cursor=nxt
        latest=self.checkpoint()
        if latest.journal!=current.journal or latest.first>current.next or latest.lowest>current.next:
            raise Unsupported("Diário mudou durante leitura")
        return current,out

    def parent_path(self,ref):
        """Resolve IDs somente quando necessários, sem enumerar discos inteiros."""
        class Descriptor(c.Structure):
            _fields_=[("size",w.DWORD),("type",c.c_int),("id",c.c_ubyte*16)]
        desc=Descriptor();desc.size=c.sizeof(desc);desc.type=0
        desc.id[:8]=struct.pack("<Q",ref)
        k=self.k
        k.OpenFileById.argtypes=[w.HANDLE,c.POINTER(Descriptor),w.DWORD,w.DWORD,c.c_void_p,w.DWORD]
        k.OpenFileById.restype=w.HANDLE
        k.GetFinalPathNameByHandleW.argtypes=[w.HANDLE,w.LPWSTR,w.DWORD,w.DWORD]
        k.GetFinalPathNameByHandleW.restype=w.DWORD
        handle=k.OpenFileById(self.handle,c.byref(desc),0x80,7,None,0x02000000|0x00200000)
        if handle in (None,INVALID):raise OSError(c.get_last_error(),"Diretório alterado ou inacessível")
        try:
            buf=c.create_unicode_buffer(32768)
            n=k.GetFinalPathNameByHandleW(handle,buf,len(buf),0)
            if not 0<n<len(buf):raise Unsupported("Caminho do diretório indisponível")
            path=buf.value
            if not path.startswith("\\\\?\\"):raise Unsupported("Caminho de volume não suportado")
            path=Path(path[4:])
            if path.anchor.casefold()!=self.root.casefold():raise Unsupported("Caminho fora da unidade")
            return path
        finally:k.CloseHandle(handle)

@contextmanager
def volume(root):
    v=Volume(root)
    try:yield v
    finally:v.close()

def cache_directory():
    """Pasta exata de metadados do WinOptimus; não exclui homônimos."""
    base = os.environ.get("LOCALAPPDATA")
    return Path(base).absolute() / "WinOptimus" / "IndiceArquivos" if base else None


def excluded_directory(path, index_cache):
    """Usa a identidade lexical do caminho Windows, sem seguir redirecionamentos."""
    path = Path(path)
    return path.name.casefold() in EXCLUDED or path == index_cache


def shortcut(name):
    """Atalhos ficam ocultos na busca, mas não são apagados."""
    return Path(name).suffix.casefold() in SHORTCUT_EXTENSIONS


def safe_parent(root,path,cache):
    """Não seguir junções, caminhos excluídos nem diretórios inacessíveis."""
    root=Path(root);path=Path(path)
    try:relative=path.relative_to(root)
    except ValueError:raise Unsupported("Diretório fora da unidade")
    current=root
    index_cache=cache_directory()
    for part in relative.parts:
        current=current/part
        key=str(current)
        if key in cache:
            if not cache[key]:return False
            continue
        if excluded_directory(current,index_cache):
            cache[key]=False;return False
        info=current.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info,"st_file_attributes",0)&REPARSE or stat.S_ISLNK(info.st_mode):
            cache[key]=False;return False
        # A prévia não deve contornar restrições que o scandir respeita.
        with os.scandir(current):pass
        if len(cache)<MAX_DIRS:cache[key]=True
    return True

def row_for(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info,"st_file_attributes",0)&REPARSE or stat.S_ISLNK(info.st_mode):
        return None,info
    return (path.name,str(path),path.name.casefold(),path.suffix.casefold(),info.st_size,info.st_mtime),info

def updates(v,changes,stop):
    """Trata alterações simples de arquivos; casos ambíguos voltam à varredura."""
    paths={};parents={};checked={}
    for r in changes:
        if stop.is_set():raise InterruptedError()
        if r.attrs&DIR:
            if r.reason&STRUCTURAL:raise Unsupported("Estrutura de diretórios alterada")
            continue
        if r.reason&UNSAFE_FILE:raise Unsupported("Links ou permissões alterados")
        if not r.reason&~CLOSE:continue
        if r.parent not in parents:parents[r.parent]=v.parent_path(r.parent)
        parent=parents[r.parent]
        if not safe_parent(v.root,parent,checked):
            # O índice completo já exclui essa árvore.
            continue
        if r.name==".":raise Unsupported("Nome de arquivo inválido")
        path=parent/r.name
        paths[str(path)]=path
    result=[]
    grouped={}
    for path in paths.values():grouped.setdefault(str(path.parent),set()).add(path.name)
    for parent_name,names in grouped.items():
        parent=Path(parent_name)
        if stop.is_set():raise InterruptedError()
        # Nomes exatos do diretório evitam duplicar arquivos em renomeações
        # que alteram somente maiúsculas/minúsculas no Windows.
        actual=set()
        with os.scandir(parent) as entries:
            for entry in entries:
                if stop.is_set():raise InterruptedError()
                if entry.name in names:actual.add(entry.name)
        for name in names:
            path=parent/name;row=None
            if name in actual:
                try:
                    row,info=row_for(path)
                    if info.st_nlink>1:raise Unsupported("Arquivo com múltiplos nomes")
                except FileNotFoundError:row=None
            result.append((str(path),row))
    return result

def preview(root,query,filters,stop,limit=1000):
    """Prévia de nomes da MFT, verificados em disco; não é índice completo.

    Os hardlinks adicionais podem não aparecer; a varredura definitiva inclui-os.
    Limites de memória e de registros evitam sobrecarregar máquinas menores.
    """
    query=query.strip().casefold()
    ext=filters.get("extension","").casefold()
    if len(query)<3 and not ext:return [],False,False
    with volume(root) as v:
        dirs={};matches=[];truncated=False
        for i,r in enumerate(v.enumerate(stop)):
            if i>=MAX_PREVIEW_RECORDS:raise Unsupported("Limite de prévia MFT")
            if r.attrs&DIR:
                if len(dirs)>=MAX_DIRS:raise Unsupported("Limite de diretórios MFT")
                dirs[r.ref]=r
            elif not r.attrs&REPARSE and not shortcut(r.name) and query in r.name.casefold() and (not ext or Path(r.name).suffix.casefold()==ext):
                if len(matches)<max(4096,limit*4):matches.append(r)
                else:truncated=True
        if stop.is_set():return [],False,False
        resolved={};checked={};out=[]
        def resolve(ref):
            chain=[];seen=set()
            while ref not in resolved:
                if ref&0xffffffffffff==5:
                    resolved[ref]=Path(root);break
                if ref in seen or ref not in dirs or len(chain)>1024:return None
                seen.add(ref);d=dirs[ref]
                # NTFS record number 5 is the volume root. It is the sole self-parent.
                if d.ref&0xffffffffffff==5:
                    resolved[ref]=Path(root);break
                if d.attrs&REPARSE or d.name.casefold() in EXCLUDED or d.name==".":
                    resolved[ref]=None;break
                chain.append(d);ref=d.parent
            path=resolved[ref]
            for d in reversed(chain):
                path=None if path is None else path/d.name
                resolved[d.ref]=path
            return path
        for r in matches:
            if stop.is_set():return [],False,False
            parent=resolve(r.parent)
            if parent is None:continue
            try:
                if not safe_parent(root,parent,checked):continue
                row,_=row_for(parent/r.name)
                if not row:continue
            except (OSError,Unsupported):continue
            size,modified=row[4:]
            low,high,since=(filters.get(k) for k in ("min_size","max_size","since"))
            if (low is not None and size<low) or (high is not None and size>=high) or (since is not None and modified<since):continue
            if len(out)>=limit:truncated=True;break
            out.append((row[0],row[1],size,modified))
        return out,truncated,True

# Alterações de estrutura que podem ser cobertas pelo caminho antigo e atual.
DIR_CREATE = 0x100
DIR_DELETE = 0x200
RENAME_OLD = 0x1000
RENAME_NEW = 0x2000
DIR_PATH_CHANGES = DIR_CREATE | DIR_DELETE | RENAME_OLD | RENAME_NEW
MAX_SUBTREES = 256


def structural_updates(v, changes, stop):
    """Planeja reconciliação localizada de pastas alteradas de maneira inequívoca.

    O caminho antigo vem do evento, o atual da listagem do pai acessível.
    Pais que também mudaram são cobertos pela própria subárvore. Segurança,
    hardlinks, pares de renomeação incompletos ou identidades
    irresolvíveis continuam exigindo reconciliação integral. Reparse é
    reconciliado pelo estado atual do caminho, nunca seguindo o destino.
    Retorna (subárvores com indicação de leitura, alterações simples).
    """
    dirs = {}
    for r in changes:
        if stop.is_set():
            raise InterruptedError()
        if r.attrs & DIR and r.reason & STRUCTURAL:
            if r.reason & UNSAFE_FILE or r.name in (".", ".."):
                raise Unsupported("Alteração estrutural ambígua ou de segurança")
            if r.reason & (DIR_PATH_CHANGES | REPARSE_CHANGE):
                dirs.setdefault(r.ref, []).append(r)
            else:
                raise Unsupported("Alteração de diretório não suportada")
    if not dirs:
        return [], updates(v, changes, stop)
    if len(dirs) > MAX_SUBTREES:
        raise Unsupported("Muitas subárvores alteradas")
    # Não aceitar apenas metade de uma renomeação (o outro lado pode ter
    # saído do intervalo do diário ou não estar registrado).
    for records_ in dirs.values():
        reason = 0
        for r in records_:
            reason |= r.reason
        if bool(reason & RENAME_OLD) != bool(reason & RENAME_NEW):
            raise Unsupported("Renomeação de diretório incompleta")
    # A cadeia de pais alterados deve terminar em um evento com pai estável.
    # Isso evita ignorar todos os eventos de um ciclo/inconsistência.
    covered = set()
    for ref, records_ in dirs.items():
        if any(r.parent not in dirs for r in records_):
            covered.add(ref)
    pending = set(dirs) - covered
    while pending:
        next_covered = {ref for ref in pending if all(r.parent in covered for r in dirs[ref])}
        if not next_covered:
            raise Unsupported("Pais de diretórios alterados não resolvidos")
        covered.update(next_covered)
        pending.difference_update(next_covered)
    parents = {}
    checked = {}
    targets = {}
    for records_ in dirs.values():
        for r in records_:
            if stop.is_set():
                raise InterruptedError()
            if r.parent in dirs:
                continue
            if r.parent not in parents:
                parents[r.parent] = v.parent_path(r.parent)
            parent = parents[r.parent]
            if not safe_parent(v.root, parent, checked):
                # Área excluída já não participa do índice.
                continue
            path = parent / r.name
            if path == Path(v.root):
                raise Unsupported("Alteração da raiz da unidade")
            targets[str(path)] = path
    if len(targets) > MAX_SUBTREES:
        raise Unsupported("Muitos caminhos estruturais")
    # Listar cada pai uma vez, conservando a caixa real do nome.
    names_by_parent = {}
    subtrees = []
    index_cache = cache_directory()
    for path in sorted(targets.values(), key=lambda p: len(str(p))):
        if stop.is_set():
            raise InterruptedError()
        text = str(path)
        if any(text.startswith(str(p) + os.sep) for p, _ in subtrees):
            continue
        parent = str(path.parent)
        if parent not in names_by_parent:
            wanted = {x.name for x in targets.values() if str(x.parent)==parent}
            with os.scandir(parent) as entries:
                names_by_parent[parent] = {e.name for e in entries if e.name in wanted}
        scan = False
        if path.name in names_by_parent[parent] and not excluded_directory(path,index_cache):
            info = path.lstat()
            scan = stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & REPARSE
        subtrees.append((path, scan))
    # Eventos internos de pastas alteradas estão cobertos pelos caminhos
    # antigos/atuais. Hardlinks ou permissões ainda exigem tratamento global:
    # uma alteração pode afetar um nome fora da subárvore.
    remaining = []
    for r in changes:
        if r.attrs & DIR:
            continue
        if r.reason & UNSAFE_FILE:
            raise Unsupported("Links ou permissões alterados")
        if r.parent not in dirs:
            remaining.append(r)
    touched = updates(v, remaining, stop)
    touched = [(path,row) for path,row in touched
               if not any(path.startswith(str(folder)+os.sep) for folder,_ in subtrees)]
    return subtrees, touched
