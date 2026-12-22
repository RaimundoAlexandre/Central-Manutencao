"""Protocolo 1: arquivos endereçados por conteúdo, ativação por ponteiro atômico."""
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path

MANIFEST = "WinOptimus-manifest.json"
MAX_FILE = 512 * 1024**2
MAX_TOTAL = 2 * 1024**3
MAX_MANIFEST = 4 * 1024**2
HEX = re.compile(r"[0-9a-f]{64}")
PART = re.compile(r'[^<>:"\\|?*\x00-\x1f]{1,180}')

def hashfile(p):
    with p.open("rb") as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
        return h.hexdigest()

def atomic(p, data):
    fd, name = tempfile.mkstemp(prefix=".write-", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if os.name == "nt":
            import ctypes
            # Replace existing pointer and force write-through on NTFS.
            fn = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
            fn.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
            if not fn(name, str(p), 0x1 | 0x8):
                raise ctypes.WinError(ctypes.get_last_error())
        else:
            os.replace(name, p)
            d = os.open(p.parent, os.O_RDONLY)
            try: os.fsync(d)
            finally: os.close(d)
    finally:
        if os.path.exists(name): os.unlink(name)

def safe_path(s):
    if not isinstance(s, str) or len(s) > 220:
        raise ValueError("Caminho inválido")
    parts = s.split("/")
    for p in parts:
        if not PART.fullmatch(p) or p in (".", "..") or p.endswith((" ", ".")):
            raise ValueError("Caminho inválido: " + s)
        if p.split(".")[0].upper() in {"CON","PRN","AUX","NUL",*[f"COM{i}" for i in range(1,10)],*[f"LPT{i}" for i in range(1,10)]}:
            raise ValueError("Nome reservado")
    if parts[0] not in ("WinOptimus.exe", "_internal", "Licencas") or (parts[0]=="WinOptimus.exe" and len(parts)!=1):
        raise ValueError("Arquivo fora do aplicativo")
    return parts

def reparse(p):
    try:
        st = p.lstat()
        return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)
    except FileNotFoundError:
        return False

def checked(base, name):
    p = base
    if reparse(p): raise ValueError("Diretório redirecionado")
    for part in safe_path(name):
        p = p / part
        if reparse(p): raise ValueError("Caminho redirecionado")
    return p

def parse(raw, tag=None):
    if len(raw) > MAX_MANIFEST: raise ValueError("Manifesto grande demais")
    d = json.loads(raw)
    if not isinstance(d, dict) or d.get("protocol") != 1 or not isinstance(d.get("version"), str) or not re.fullmatch(r"\d{1,6}\.\d{1,6}\.\d{1,6}",d["version"]):
        raise ValueError("Manifesto incompatível")
    if tag and "v"+d["version"] != tag: raise ValueError("Versão do manifesto incompatível")
    files = d.get("files")
    if not isinstance(files, list) or not 1 <= len(files) <= 10000: raise ValueError("Lista inválida")
    seen=set(); blobs={}; total=0
    for f in files:
        if not isinstance(f,dict): raise ValueError("Entrada inválida")
        name=f.get("path"); safe_path(name)
        lower=name.casefold()
        if lower in seen: raise ValueError("Arquivos duplicados")
        seen.add(lower)
        for k in ("sha256","blob"):
            if not isinstance(f.get(k),str) or not HEX.fullmatch(f[k]): raise ValueError("Hash inválido")
        for k in ("size","packed"):
            if type(f.get(k)) is not int or not 0 <= f[k] <= MAX_FILE: raise ValueError("Tamanho inválido")
        if not f["packed"]: raise ValueError("Blob vazio")
        if f["blob"] in blobs and blobs[f["blob"]] != (f["packed"],f["size"],f["sha256"]): raise ValueError("Blob conflitante")
        blobs[f["blob"]]=(f["packed"],f["size"],f["sha256"])
        total+=f["size"]
    if "winoptimus.exe" not in seen or total>MAX_TOTAL or len(blobs)>990: raise ValueError("Manifesto fora dos limites")
    if any(any("/".join(p.split("/")[:i]) in seen for i in range(1,len(p.split("/")))) for p in seen): raise ValueError("Conflito de caminhos")
    return d

def valid(p,f):
    try: return not reparse(p) and p.is_file() and p.stat().st_size==f["size"] and hashfile(p)==f["sha256"]
    except OSError: return False

def active(root):
    app=root/"App"
    if reparse(root) or reparse(app) or reparse(app/"current.txt"): raise ValueError("Pasta da instalação redirecionada")
    slot=(app/"current.txt").read_text("ascii").strip()
    if slot not in ("A","B") or reparse(app/slot): raise ValueError("Instalação inválida")
    return app/slot

def plan(root, d):
    a=active(root)
    return [f for f in d["files"] if not valid(checked(a,f["path"]),f)]

def clean_slot(p):
    if reparse(p): raise ValueError("Pasta de atualização redirecionada")
    if p.exists():
        # Não segue junctions nem links, inclusive nas versões anteriores.
        for base, dirs, files in os.walk(p, followlinks=False):
            for name in dirs+files:
                if reparse(Path(base)/name): raise ValueError("Arquivo redirecionado na pasta de atualização")
        shutil.rmtree(p)

def unpack(blob, dest, f):
    if len(blob)!=f["packed"] or hashlib.sha256(blob).hexdigest()!=f["blob"]:
        raise ValueError("Download corrompido")
    dec=zlib.decompressobj()
    data=dec.decompress(blob,f["size"]+1)
    if len(data)!=f["size"] or not dec.eof or dec.unused_data or dec.unconsumed_tail or hashlib.sha256(data).hexdigest()!=f["sha256"]:
        raise ValueError("Conteúdo corrompido")
    atomic(dest,data)

def stage(root, raw, fetch, progress, cancel):
    d=parse(raw); a=active(root); b=a.parent/("B" if a.name=="A" else "A")
    missing=plan(root,d); missing_paths={f["path"] for f in missing}; needed=sum({f["blob"]:f["packed"] for f in missing}.values())
    # Caso hardlinks não estejam disponíveis, reserve espaço para a cópia local.
    if shutil.disk_usage(a.parent).free < sum(f["size"] for f in d["files"])+32*1024**2:
        raise OSError("Espaço insuficiente para preparar uma atualização segura")
    clean_slot(b); b.mkdir()
    done=0; reused={}
    try:
        for f in d["files"]:
            if cancel.is_set(): raise InterruptedError("Atualização cancelada")
            dest=checked(b,f["path"]); dest.parent.mkdir(parents=True,exist_ok=True)
            src=checked(a,f["path"])
            if f["path"] in missing_paths:
                src=reused.get(f["blob"])
                if src is None:
                    blob=fetch(f,lambda n: progress(done+n,max(1,needed)))
                    unpack(blob,dest,f)
                    done+=f["packed"]; progress(done, max(1,needed))
                else:
                    shutil.copyfile(src,dest)
            else:
                if not valid(src,f): raise ValueError("Arquivo existente foi alterado durante a preparação")
                # Gerações somente de leitura pela aplicação; nunca sobrescrever
                # arquivos existentes no slot novo. Dados e ferramentas ficam fora.
                try: os.link(src,dest)
                except OSError: shutil.copyfile(src,dest)
            if not valid(dest,f): raise ValueError("Arquivo local alterado durante preparação")
            if f["path"] in missing_paths: reused[f["blob"]]=dest
        atomic(b/MANIFEST,raw)
        return b
    except BaseException:
        clean_slot(b)
        raise

def verify_slot(b,raw,tag=None):
    d=parse(raw,tag)
    for f in d["files"]:
        if not valid(checked(b,f["path"]),f): raise ValueError("Falha de integridade: "+f["path"])
    return d
