"""Índice local incremental de metadados, sem ler conteúdo dos arquivos."""
import ctypes as c
from ctypes import wintypes as w
import os, sqlite3, stat, time, hashlib
from pathlib import Path
from contextlib import closing
import ntfs_indice as ntfs
from threading import RLock

LIMIT=1000
SCHEMA=3  # Revisão da política de cobertura: exclui o cache próprio.
INTERVAL=900
JOURNAL_INTERVAL=60
# Consultas da prévia e a promoção do índice precisam coordenar handles no Windows.
_PREVIEW_LOCK=RLock()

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
    folder=ntfs.cache_directory()
    if folder is None:raise RuntimeError("Perfil local indisponível.")
    return folder

def database(root,identity,folder=None):
    folder=Path(folder) if folder is not None else cache()
    key=hashlib.sha256((str(root)+"|"+identity).encode()).hexdigest()[:32]
    return folder/(key+".sqlite")

def _safe_cache_path(path):
    path=Path(path).absolute()
    for candidate in (*reversed(path.parents),path):
        try:info=candidate.lstat()
        except FileNotFoundError:continue
        if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&ntfs.REPARSE:
            raise OSError("Caminho do índice redirecionado; operação recusada.")
    return path


def _safe_database(path):
    path=_safe_cache_path(path)
    for suffix in ("-wal","-shm","-journal"):
        _safe_cache_path(Path(str(path)+suffix))
    return path


def _connect_read(path):
    path=_safe_database(path)
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=3)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA query_only=ON")
    return db


def _connect_write(path,timeout=10):
    db=sqlite3.connect(_safe_database(path),timeout=timeout)
    db.execute("PRAGMA trusted_schema=OFF")
    return db

def estado(path):
    """Metadados do índice válido; fecha o handle explicitamente no Windows."""
    if not Path(path).is_file():return None
    try:
        with closing(_connect_read(path)) as db:
            if db.execute("PRAGMA user_version").fetchone()[0]!=SCHEMA:return None
            return db.execute("SELECT created,total,skipped FROM meta").fetchone()
    except (OSError,sqlite3.Error):
        return None

def _upgrade_policy(dest,stop,valid):
    """Migra a política 2→3 sem reconstruir o índice nem perder o checkpoint.

    Remove apenas linhas do cache próprio, com os gatilhos FTS existentes.
    Cancelamento ou troca de unidade deixa a transação anterior intacta.
    """
    if not dest.is_file():return
    try:
        with closing(_connect_read(dest)) as db:
            if db.execute("PRAGMA user_version").fetchone()[0]!=2:return
    except (OSError,sqlite3.Error):
        return  # Índice ilegível segue a reconstrução convencional.
    folder=ntfs.cache_directory()
    if folder is None:raise RuntimeError("Perfil local indisponível para migrar índice.")
    prefix=str(folder).lower().rstrip(os.sep)+os.sep
    with closing(_connect_write(dest)) as db:
        db.create_function("cache_proprio",1,lambda path:int(path.lower().startswith(prefix)))
        db.set_progress_handler(lambda:1 if stop.is_set() else 0,10000)
        try:
            with db:
                if stop.is_set():raise InterruptedError()
                if not valid():raise RuntimeError("A unidade mudou durante atualização.")
                removed=db.execute("DELETE FROM entries WHERE cache_proprio(path)").rowcount
                db.execute("UPDATE meta SET total=total-?",(removed,))
                db.execute("PRAGMA user_version=3")
                if stop.is_set():raise InterruptedError()
                if not valid():raise RuntimeError("A unidade mudou durante atualização.")
        except sqlite3.OperationalError:
            if stop.is_set():raise InterruptedError() from None
            raise
        finally:db.set_progress_handler(None,0)


def _checkpoint(root):
    try:
        with ntfs.volume(root) as v:return v.checkpoint()
    except (OSError,ntfs.Unsupported):
        return None

def _save_checkpoint(db,checkpoint):
    db.execute("CREATE TABLE IF NOT EXISTS usn_state(journal TEXT NOT NULL, next_usn INTEGER NOT NULL)")
    db.execute("DELETE FROM usn_state")
    if checkpoint:
        db.execute("INSERT INTO usn_state VALUES(?,?)",(str(checkpoint.journal),checkpoint.next))

def _load_checkpoint(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='usn_state'").fetchone():return None
    r=db.execute("SELECT journal,next_usn FROM usn_state").fetchone()
    if r is None:return None
    return ntfs.Checkpoint(int(r[0]),0,r[1],0)

def intervalo(path):
    try:
        with closing(_connect_read(path)) as db:
            return JOURNAL_INTERVAL if _load_checkpoint(db) else INTERVAL
    except (OSError,sqlite3.Error,ValueError):return INTERVAL

def _journal_refresh(root,dest,stop,valid,notice):
    """Aplica somente mudanças seguras, sem modificar a imagem anterior até commit."""
    with closing(_connect_write(dest)) as db:
        previous=_load_checkpoint(db)
        if previous is None:raise ntfs.Unsupported("Índice ainda não possui ponto USN")
        with ntfs.volume(root) as v:
            checkpoint,changes=v.changes(previous,stop)
            # Limita número de caminhos tocados e revalida o volume antes de gravar.
            subtrees,touched=ntfs.structural_updates(v,changes,stop)
            if subtrees:
                _stage_subtrees(db,subtrees,stop)
            if stop.is_set():raise InterruptedError()
            if not valid():raise RuntimeError("A unidade mudou durante a atualização.")
            notice(f"Diário NTFS: {len(touched):,} arquivos e {len(subtrees):,} pastas alterados")
            with db:
                total,skipped=db.execute("SELECT total,skipped FROM meta").fetchone()
                if subtrees:
                    # As alterações estruturais só atingem as faixas de caminho
                    # preparadas. O restante do índice/FTS mantém seus IDs.
                    _apply_subtrees(db,subtrees)
                    total=db.execute("SELECT count(*) FROM entries").fetchone()[0]
                for path,row in touched:
                    if stop.is_set():raise InterruptedError()
                    if row is None:
                        total-=db.execute("DELETE FROM entries WHERE path=?",(path,)).rowcount
                    else:
                        if db.execute("SELECT 1 FROM entries WHERE path=?",(path,)).fetchone() is None:total+=1
                        db.execute("""INSERT INTO entries(name,path,folded,ext,size,modified)
                            VALUES(?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET name=excluded.name,
                            folded=excluded.folded, ext=excluded.ext, size=excluded.size, modified=excluded.modified""",row)
                if not valid():raise RuntimeError("A unidade mudou durante a atualização.")
                if stop.is_set():raise InterruptedError()
                db.execute("UPDATE meta SET created=?,total=?",(time.time(),total))
                _save_checkpoint(db,checkpoint)
            return total,skipped



MAX_JOURNAL_SUBTREE_ROWS=50_000

def _stage_subtrees(db,subtrees,stop):
    """Prepara somente as pastas alteradas antes da transação persistente.

    Não afirma cobertura em caso de acesso indisponível, volume instável ou
    excesso de arquivos. Tabela temporária é descartada junto com a conexão.
    """
    db.execute("CREATE TEMP TABLE incoming(name TEXT,path TEXT PRIMARY KEY,folded TEXT,ext TEXT,size INTEGER,modified REAL) WITHOUT ROWID")
    total=0
    for folder,scan in subtrees:
        if stop.is_set():raise InterruptedError()
        if not scan:continue
        def limit(count):
            if total+count>MAX_JOURNAL_SUBTREE_ROWS:
                raise ntfs.Unsupported("Subárvores grandes demais para atualização localizada")
        result=_scan(folder,db,"incoming",stop,limit)
        if result is None or stop.is_set():raise InterruptedError()
        total+=result[0]
        if result[1] or total>MAX_JOURNAL_SUBTREE_ROWS:
            raise ntfs.Unsupported("Cobertura localizada indisponível")
    db.commit() # somente tabela temporária

def _apply_subtrees(db,subtrees):
    """Remove linhas obsoletas por faixa BINARY indexada; mantém as demais."""
    for folder,_ in subtrees:
        prefix=str(folder)+os.sep
        upper=prefix[:-1]+chr(ord(os.sep)+1)
        db.execute("""DELETE FROM entries WHERE path>=? AND path<?
            AND NOT EXISTS (SELECT 1 FROM incoming WHERE incoming.path=entries.path)""",(prefix,upper))
    db.execute("""INSERT INTO entries(name,path,folded,ext,size,modified)
        SELECT name,path,folded,ext,size,modified FROM incoming WHERE 1
        ON CONFLICT(path) DO UPDATE SET name=excluded.name,folded=excluded.folded,
        ext=excluded.ext,size=excluded.size,modified=excluded.modified
        WHERE entries.name<>excluded.name OR entries.size<>excluded.size
        OR entries.modified<>excluded.modified OR entries.ext<>excluded.ext""")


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
    PRAGMA user_version=3;
    """)

def _scan(root,db,table,stop,progress,snapshot=None):
    """Enumera metadados sem seguir reparses nem entrar no cache do índice."""
    root=Path(root);stack=[root];batch=[];count=skipped=0
    index_cache=ntfs.cache_directory()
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
                            if not ntfs.excluded_directory(entry.path,index_cache):stack.append(entry.path)
                        elif stat.S_ISREG(info.st_mode):
                            batch.append((entry.name,entry.path,entry.name.casefold(),Path(entry.name).suffix.casefold(),info.st_size,info.st_mtime));count+=1
                            if len(batch)>=4096:
                                db.executemany(insert,batch);batch.clear();progress(count)
                                if snapshot and count%16384==0:snapshot(count,skipped)
                    except OSError:skipped+=1
        except OSError:
            if folder==root:raise
            skipped+=1
    if batch:db.executemany(insert,batch)
    return count,skipped

def _refresh(root,dest,stop,progress,valid,checkpoint=None,scan=None):
    """Varre metadados em tabela temporária; modifica apenas registros alterados.
    Leitores continuam consultando a versão anterior até o commit."""
    with closing(_connect_write(dest)) as db:
        db.execute("PRAGMA temp_store=FILE")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TEMP TABLE incoming(name TEXT,path TEXT PRIMARY KEY,folded TEXT,ext TEXT,size INTEGER,modified REAL) WITHOUT ROWID")
        result=(scan or _scan)(root,db,"incoming",stop,progress)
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
                _save_checkpoint(db,checkpoint)
        except (sqlite3.OperationalError,InterruptedError):
            if stop.is_set():return None
            raise
        finally:db.set_progress_handler(None,0)
        return result

def montar(root,dest,stop,progress=lambda n:None,valid=lambda:True,*,auto=False,notice=lambda s:None,engine=None):
    """Rust em lotes padrão no Windows NTFS; MFT híbrida opt-in. Falhas nativas usam Python.

    A tentativa estrita "rust" propaga falhas para os testes e benchmark. A queda
    para Python reinicia toda a operação; transações e staging nativos são descartados.
    """
    if engine is None:
        engine=os.environ.get("WINOPTIMUS_INDEX_ENGINE","batch-auto" if os.name=="nt" else "python")
    if engine not in ("python","rust","auto","mft","mft-auto","batch","batch-auto"):
        raise ValueError("Motor de indexação inválido.")
    scan=None
    if engine in ("mft","mft-auto","batch","batch-auto"):
        from indice_rust import MotorNativoIndisponivel
        from indice_mft import scan as mft_scan
        from functools import partial
        try:
            return _montar(root,dest,stop,progress,valid,auto=auto,notice=notice,
                           scan=partial(mft_scan,batch_only=engine in ("batch","batch-auto"),notice=notice))
        except MotorNativoIndisponivel as exc:
            if engine not in ("mft-auto","batch-auto"):raise
            if stop.is_set():return None
            label="Rust em lotes" if engine=="batch-auto" else "MFT"
            notice(f"Motor {label} indisponível; reiniciando com Python ({exc}).")
        return _montar(root,dest,stop,progress,valid,auto=auto,notice=notice)
    if engine!="python":
        from indice_rust import MotorNativoIndisponivel,scan as native_scan,carregar
        try:
            carregar()
            return _montar(root,dest,stop,progress,valid,auto=auto,notice=notice,scan=native_scan)
        except MotorNativoIndisponivel as exc:
            if engine=="rust":raise
            if stop.is_set():return None
            notice(f"Motor Rust indisponível; reiniciando com Python ({exc}).")
    return _montar(root,dest,stop,progress,valid,auto=auto,notice=notice)


def _montar(root,dest,stop,progress,valid,*,auto=False,notice=lambda s:None,scan=None):
    """O protocolo de atualização permanece idêntico para ambos os motores."""
    root=Path(root);dest=_safe_cache_path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    _safe_cache_path(dest)
    if stop.is_set():return None
    previous=estado(dest)
    if previous is None and dest.is_file():
        try:_upgrade_policy(dest,stop,valid)
        except InterruptedError:return None
        previous=estado(dest)
    if previous is not None:
        try:
            return _journal_refresh(root,dest,stop,valid,notice)
        except InterruptedError:return None
        except (OSError,ntfs.Unsupported,ValueError) as exc:
            # Se o diário não garante equivalência, não afirmar um índice atualizado.
            motivo=str(exc)[:220]
            if auto and time.time()-previous[0]<INTERVAL:
                notice(f"USN: {motivo}. Reconciliação completa no próximo intervalo.")
                return None
            notice(f"Reconciliação completa: {motivo}")
            return _refresh(root,dest,stop,progress,valid,_checkpoint(root),scan)
    tmp=dest.with_suffix(".building")
    with _PREVIEW_LOCK:
        for p in (tmp,Path(str(tmp)+"-wal"),Path(str(tmp)+"-shm"),Path(str(tmp)+"-journal")):p.unlink(missing_ok=True)
    db=_connect_write(tmp)
    try:
        checkpoint=_checkpoint(root)
        db.execute("PRAGMA journal_mode=WAL")
        _schema(db)
        db.execute("DROP TRIGGER entries_ai")
        def snapshot(n,skipped):
            db.execute("DELETE FROM meta")
            db.execute("INSERT INTO meta VALUES(?,?,?)",(time.time(),n,skipped))
            db.commit()
        result=(scan or _scan)(root,db,"entries",stop,progress,snapshot)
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
        db.execute("DELETE FROM meta")
        db.execute("INSERT INTO meta VALUES (?,?,?)",(time.time(),*result))
        _save_checkpoint(db,checkpoint)
        db.commit()
        # Nenhum leitor parcial pode manter o .building aberto na promoção.
        with _PREVIEW_LOCK:
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            db.close();db=None
            if stop.is_set():return None
            if not valid():raise RuntimeError("A unidade mudou durante a indexação.")
            tmp.replace(dest)
        return result
    finally:
        with _PREVIEW_LOCK:
            if db is not None:db.close()
            for p in (tmp,Path(str(tmp)+"-wal"),Path(str(tmp)+"-shm"),Path(str(tmp)+"-journal")):p.unlink(missing_ok=True)

def consultar(databases,query,limit=LIMIT,*,extension="",min_size=None,max_size=None,since=None,details=False,partial=False):
    query=query.strip().casefold()
    result=[];total=skips=0;dates=[]
    for path in databases:
        if not Path(path).is_file():continue
        with closing(_connect_read(path)) as db:
            if db.execute("PRAGMA user_version").fetchone()[0]!=SCHEMA:continue
            # Mesma fotografia para contadores e linhas, mesmo com atualização concorrente.
            db.execute("BEGIN")
            meta=db.execute("SELECT created,total,skipped FROM meta").fetchone()
            if meta is None:continue
            date,n,skipped=meta
            dates.append(date);total+=n;skips+=skipped
            remaining=limit+1-len(result)
            if remaining<=0 or not (query or extension or min_size is not None or max_size is not None or since is not None):continue
            clauses=["ext NOT IN (?,?)"];params=list(ntfs.SHORTCUT_EXTENSIONS);source="entries"
            if len(query)>=3 and not partial:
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

def consultar_parcial(destinations,query,**filters):
    """Lê snapshots confirmados de construção, sem usar o FTS ainda incompleto."""
    with _PREVIEW_LOCK:
        try:
            return consultar([Path(d).with_suffix(".building") for d in destinations],query,
                             details=True,partial=True,**filters)
        except (OSError,sqlite3.Error):
            # Schema ainda sendo criado, índice promovido ou cancelado.
            return [],False,0,0,None
