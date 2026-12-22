"""Índice local por volume, atualizado sob demanda, sem ler conteúdo dos arquivos."""
import ctypes as c
from ctypes import wintypes as w
import os, sqlite3, stat, time, hashlib
from pathlib import Path

LIMIT=1000

def volumes():
    kernel=c.WinDLL("kernel32",use_last_error=True)
    kernel.GetLogicalDrives.restype=w.DWORD
    kernel.GetDriveTypeW.argtypes=[w.LPCWSTR];kernel.GetDriveTypeW.restype=w.UINT
    volumeinfo=kernel.GetVolumeInformationW
    volumeinfo.argtypes=[w.LPCWSTR,w.LPWSTR,w.DWORD,c.POINTER(w.DWORD),c.POINTER(w.DWORD),c.POINTER(w.DWORD),w.LPWSTR,w.DWORD];volumeinfo.restype=w.BOOL
    mask=kernel.GetLogicalDrives();result={}
    for i in range(26):
        if not mask&(1<<i):continue
        root=chr(65+i)+":\\"
        if kernel.GetDriveTypeW(root) not in (2,3):continue
        serial=w.DWORD()
        if not volumeinfo(root,None,0,c.byref(serial),None,None,None,0):continue
        result[root]=f"{root[0]}-{serial.value:08x}"
    return result

def cache():
    base=os.environ.get("LOCALAPPDATA")
    if not base:raise RuntimeError("Perfil local indisponível.")
    return Path(base)/"WinOptimus"/"IndiceArquivos"

def database(root,identity,folder=None):
    folder=Path(folder) if folder is not None else cache()
    key=hashlib.sha256((str(root)+"|"+identity).encode()).hexdigest()[:32]
    return folder/(key+".sqlite")

def montar(root,dest,stop,progress=lambda n:None,valid=lambda:True):
    """Constrói um índice candidato; conserva a versão anterior se cancelado ou falhar."""
    root=Path(root);dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    db=sqlite3.connect(tmp)
    count=skipped=0
    try:
        db.execute("CREATE VIRTUAL TABLE files USING fts5(name UNINDEXED, path UNINDEXED, folded, tokenize='trigram')")
        db.execute("CREATE TABLE meta (created REAL, total INTEGER, skipped INTEGER)")
        stack=[root];batch=[]
        while stack:
            if stop.is_set():return None
            folder=stack.pop()
            try:
                with os.scandir(folder) as entries:
                    for entry in entries:
                        if stop.is_set():return None
                        try:
                            info=entry.stat(follow_symlinks=False)
                            if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:continue
                            if stat.S_ISDIR(info.st_mode):
                                if entry.name.casefold() not in ("system volume information","$recycle.bin"):stack.append(entry.path)
                            elif stat.S_ISREG(info.st_mode):
                                batch.append((entry.name,entry.path,entry.name.casefold()));count+=1
                                if len(batch)>=4096:
                                    db.executemany("INSERT INTO files VALUES (?,?,?)",batch);batch.clear();progress(count)
                        except OSError:skipped+=1
            except OSError:
                if folder==root:raise
                skipped+=1
        if batch:db.executemany("INSERT INTO files VALUES (?,?,?)",batch)
        db.execute("INSERT INTO meta VALUES (?,?,?)",(time.time(),count,skipped))
        db.commit();db.close();db=None
        if stop.is_set():return None
        if not valid():raise RuntimeError("A unidade mudou durante a indexação.")
        tmp.replace(dest)
        return count,skipped
    finally:
        if db is not None:db.close()
        tmp.unlink(missing_ok=True)

def consultar(databases,query,limit=LIMIT):
    query=query.strip().casefold()
    result=[];total=skips=0;dates=[]
    for path in databases:
        if not Path(path).is_file():continue
        with sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True) as db:
            date,n,skipped=db.execute("SELECT created,total,skipped FROM meta").fetchone()
            dates.append(date);total+=n;skips+=skipped
            remaining=limit+1-len(result)
            if not query or remaining<=0:continue
            if len(query)>=3:
                # Phrase literal: aspas e operadores não são interpretados como consulta.
                rows=db.execute("SELECT name,path FROM files WHERE folded MATCH ? LIMIT ?",('"'+query.replace('"','""')+'"',remaining))
            else:
                rows=db.execute("SELECT name,path FROM files WHERE instr(folded,?)>0 LIMIT ?",(query,remaining))
            result.extend(rows.fetchall())
    return result[:limit],len(result)>limit,total,skips,min(dates) if dates else None
