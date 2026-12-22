"""Índice local incremental de metadados, sem ler conteúdo dos arquivos."""
import ctypes as c
from ctypes import wintypes as w
import os, sqlite3, stat, time, hashlib
from pathlib import Path
from contextlib import closing

LIMIT=1000
SCHEMA=2
INTERVAL=900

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

def _connect_read(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,timeout=3)

def estado(path):
    """Metadados do índice válido; fecha o handle explicitamente no Windows."""
    if not Path(path).is_file():return None
    try:
        with closing(_connect_read(path)) as db:
            if db.execute("PRAGMA user_version").fetchone()[0]!=SCHEMA:return None
            return db.execute("SELECT created,total,skipped FROM meta").fetchone()
    except sqlite3.Error:
        return None

def _schema(db):
    db.executescript("""
    CREATE TABLE entries(id INTEGER PRIMARY KEY, name TEXT NOT NULL, path TEXT NOT NULL UNIQUE,
       folded TEXT NOT NULL, ext TEXT NOT NULL, size INTEGER NOT NULL, modified REAL NOT NULL);
    CREATE VIRTUAL TABLE files USING fts5(folded, content='entries', content_rowid='id', tokenize='trigram');
    CREATE TRIGGER entries_ai AFTER INSERT ON entries BEGIN
      INSERT INTO files(rowid,folded) VALUES(new.id,new.folded);
    END;
    CREATE TRIGGER entries_ad AFTER DELETE ON entries BEGIN
      INSERT INTO files(files,rowid,folded) VALUES('delete',old.id,old.folded);
    END;
    CREATE TRIGGER entries_au AFTER UPDATE OF folded ON entries WHEN old.folded<>new.folded BEGIN
      INSERT INTO files(files,rowid,folded) VALUES('delete',old.id,old.folded);
      INSERT INTO files(rowid,folded) VALUES(new.id,new.folded);
    END;
    CREATE TABLE meta(created REAL,total INTEGER,skipped INTEGER);
    PRAGMA user_version=2;
    """)

def _scan(root,db,table,stop,progress):
    root=Path(root);stack=[root];batch=[];count=skipped=0
    insert=f"INSERT INTO {table}(name,path,folded,ext,size,modified) VALUES(?,?,?,?,?,?)"
    while stack:
        if stop.is_set():return None
        folder=Path(stack.pop())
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
                            batch.append((entry.name,entry.path,entry.name.casefold(),Path(entry.name).suffix.casefold(),info.st_size,info.st_mtime));count+=1
                            if len(batch)>=4096:
                                db.executemany(insert,batch);batch.clear();progress(count)
                    except OSError:skipped+=1
        except OSError:
            if folder==root:raise
            skipped+=1
    if batch:db.executemany(insert,batch)
    return count,skipped

def _refresh(root,dest,stop,progress,valid):
    """Varre metadados em tabela temporária; modifica apenas registros alterados.
    Leitores continuam consultando a versão anterior até o commit."""
    with closing(sqlite3.connect(dest,timeout=10)) as db:
        db.execute("PRAGMA temp_store=FILE")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TEMP TABLE incoming(name TEXT,path TEXT PRIMARY KEY,folded TEXT,ext TEXT,size INTEGER,modified REAL) WITHOUT ROWID")
        result=_scan(root,db,"incoming",stop,progress)
        if result is None or stop.is_set():return None
        db.commit() # staging não altera o índice persistente
        if not valid():raise RuntimeError("A unidade mudou durante a indexação.")
        db.set_progress_handler(lambda:1 if stop.is_set() else 0,10000)
        try:
            with db:
                db.execute("DELETE FROM entries WHERE NOT EXISTS (SELECT 1 FROM incoming WHERE incoming.path=entries.path)")
                db.execute("""INSERT INTO entries(name,path,folded,ext,size,modified)
                    SELECT name,path,folded,ext,size,modified FROM incoming WHERE 1
                    ON CONFLICT(path) DO UPDATE SET name=excluded.name,folded=excluded.folded,
                    ext=excluded.ext,size=excluded.size,modified=excluded.modified
                    WHERE entries.name<>excluded.name OR entries.size<>excluded.size
                    OR entries.modified<>excluded.modified OR entries.ext<>excluded.ext""")
                if stop.is_set():raise InterruptedError()
                if not valid():raise RuntimeError("A unidade mudou durante a indexação.")
                db.execute("DELETE FROM meta")
                db.execute("INSERT INTO meta VALUES(?,?,?)",(time.time(),*result))
        except (sqlite3.OperationalError,InterruptedError):
            if stop.is_set():return None
            raise
        finally:db.set_progress_handler(None,0)
        return result

def montar(root,dest,stop,progress=lambda n:None,valid=lambda:True):
    """Cria uma vez, depois faz sincronização incremental transacional."""
    root=Path(root);dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    if stop.is_set():return None
    if estado(dest) is not None:return _refresh(root,dest,stop,progress,valid)
    tmp=dest.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    db=sqlite3.connect(tmp)
    try:
        _schema(db)
        db.execute("DROP TRIGGER entries_ai")
        result=_scan(root,db,"entries",stop,progress)
        if result is None or stop.is_set():return None
        progress(result[0])
        db.set_progress_handler(lambda:1 if stop.is_set() else 0,10000)
        try:
            db.execute("INSERT INTO files(files) VALUES('rebuild')")
        except sqlite3.OperationalError:
            if stop.is_set():return None
            raise
        finally:db.set_progress_handler(None,0)
        db.execute("""CREATE TRIGGER entries_ai AFTER INSERT ON entries BEGIN
          INSERT INTO files(rowid,folded) VALUES(new.id,new.folded); END""")
        db.execute("INSERT INTO meta VALUES (?,?,?)",(time.time(),*result))
        db.commit();db.execute("PRAGMA journal_mode=WAL");db.close();db=None
        if stop.is_set():return None
        if not valid():raise RuntimeError("A unidade mudou durante a indexação.")
        tmp.replace(dest)
        return result
    finally:
        if db is not None:db.close()
        tmp.unlink(missing_ok=True)

def consultar(databases,query,limit=LIMIT,*,extension="",min_size=None,max_size=None,since=None,details=False):
    query=query.strip().casefold()
    result=[];total=skips=0;dates=[]
    for path in databases:
        if not Path(path).is_file():continue
        with closing(_connect_read(path)) as db:
            if db.execute("PRAGMA user_version").fetchone()[0]!=SCHEMA:continue
            # Mesma fotografia para contadores e linhas, mesmo com atualização concorrente.
            db.execute("BEGIN")
            date,n,skipped=db.execute("SELECT created,total,skipped FROM meta").fetchone()
            dates.append(date);total+=n;skips+=skipped
            remaining=limit+1-len(result)
            if remaining<=0 or not (query or extension or min_size is not None or max_size is not None or since is not None):continue
            clauses=[];params=[];source="entries"
            if len(query)>=3:
                source="files JOIN entries ON entries.id=files.rowid"
                clauses.append("files MATCH ?");params.append('"'+query.replace('"','""')+'"')
            elif query:
                clauses.append("instr(entries.folded,?)>0");params.append(query)
            if extension:
                clauses.append("ext=?");params.append(extension.casefold())
            for field,op,value in (("size",">=",min_size),("size","<",max_size),("modified",">=",since)):
                if value is not None:clauses.append(f"{field}{op}?");params.append(value)
            fields="name,path,size,modified" if details else "name,path"
            rows=db.execute(f"SELECT {fields} FROM {source} WHERE "+" AND ".join(clauses)+" LIMIT ?",(*params,remaining))
            result.extend(rows.fetchall())
    return result[:limit],len(result)>limit,total,skips,min(dates) if dates else None
