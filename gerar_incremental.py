"""Usa exatamente os arquivos distribuídos pelo instalador."""
import json, hashlib, shutil, zlib, sys
from pathlib import Path
from incremental import MANIFEST, parse, hashfile, safe_path
from versao import VERSION

def build(slot, out):
    out.mkdir(parents=True,exist_ok=True)
    files=[]
    for p in sorted(slot.rglob("*")):
        if not p.is_file() or p.name==MANIFEST: continue
        name=p.relative_to(slot).as_posix()
        safe_path(name)
        raw=p.read_bytes()
        blob=zlib.compress(raw,6)
        h=hashlib.sha256(blob).hexdigest()
        (out/("file-"+h+".bin")).write_bytes(blob)
        files.append(dict(path=name,size=len(raw),sha256=hashlib.sha256(raw).hexdigest(),blob=h,packed=len(blob)))
    raw=json.dumps(dict(protocol=1,version=VERSION,files=files),separators=(",",":"),ensure_ascii=True).encode()
    parse(raw,"v"+VERSION)
    (out/MANIFEST).write_bytes(raw)
    (slot/MANIFEST).write_bytes(raw)
    print(f"{len(files)} arquivos; {len(list(out.glob('file-*.bin')))} blobs.")
if __name__=="__main__":
    build(Path(sys.argv[1]),Path(sys.argv[2]))
