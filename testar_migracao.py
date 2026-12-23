"""Teste Windows real, isolado em pasta temporária do runner."""
import hashlib, os, subprocess, sys, tempfile, time, secrets, importlib.util, io, json
from unittest.mock import patch
from pathlib import Path
import psutil
from threading import Event
from incremental import MANIFEST,stage,active,parse
from versao import VERSION

def wait_for(fn,limit=45):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        if fn(): return
        time.sleep(.25)
    raise RuntimeError("Tempo de espera excedido")

def install(exe,root,update=False):
    args=[str(exe.resolve()),"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/NORESTARTAPPLICATIONS","/DIR="+str(root)]
    if update: args.append("/WINOPTIMUSUPDATE=1")
    subprocess.run(args,check=True,timeout=120)

def main():
    with tempfile.TemporaryDirectory(prefix="WinOptimus-CI-") as tmp:
        root=Path(tmp)/"app"
        install(Path(os.environ.get("WINOPTIMUS_OLD_SETUP","old-release/WinOptimus-Setup.exe")),root)
        (root/"Dados").mkdir(exist_ok=True)
        (root/"Dados/teste.txt").write_text("dados")
        (root/"Ferramentas/teste.txt").write_text("ferramenta")
        if VERSION=="1.3.3": install(Path("release/WinOptimus-Setup.exe"),root,True)
        assert not (root/"_internal").exists()
        assert (root/"Dados/teste.txt").read_text()=="dados"
        assert (root/"Ferramentas/teste.txt").read_text()=="ferramenta"
        a=active(root); assert a.name=="A"
        raw=Path("release/incremental",MANIFEST).read_bytes(); d=parse(raw)
        # Simula uma pequena alteração em arquivo não executável. O restante
        # deve ser reaproveitado; o protocolo real de aplicação será executado.
        f=next(f for f in d["files"] if f["path"].startswith("Licencas/"))
        if VERSION=="1.3.3": (a/f["path"]).unlink()
        downloads=[]
        def fetch(x,report):
            downloads.append(x["path"])
            return (Path("release/incremental")/("file-"+x["blob"]+".bin")).read_bytes()
        stage_fn=stage
        if os.environ.get("WINOPTIMUS_TEST_FROM_134")=="1":
            from testar_compatibilidade_134 import carregar_antigo
            stage_fn=carregar_antigo("incremental",os.environ["WINOPTIMUS_134_SOURCE"]).stage
        if os.environ.get("WINOPTIMUS_OLD_SOURCE"):
            # Exercita consulta, negociação e download do atualizador original,
            # usando os arquivos locais do candidato como transporte de teste.
            pasta=Path(os.environ["WINOPTIMUS_OLD_SOURCE"])
            def importar(nome):
                spec=importlib.util.spec_from_file_location("_anterior_"+nome,pasta/(nome+".py"))
                modulo=importlib.util.module_from_spec(spec)
                sys.modules[spec.name]=modulo
                spec.loader.exec_module(modulo)
                return modulo
            antigo=importar("incremental"); versao=importar("versao")
            assert "v"+versao.VERSION==os.environ["WINOPTIMUS_OLD_TAG"]
            with patch.dict(sys.modules,{"incremental":antigo,"versao":versao}):
                updater=importar("atualizador")
                tag="v"+d["version"]
                base=f"https://github.com/{versao.REPO}/releases/download/{tag}/"
                meta={"tag_name":tag,"draft":False,"prerelease":False,"assets":[
                    {"name":MANIFEST,"state":"uploaded","browser_download_url":base+MANIFEST,
                     "digest":"sha256:"+hashlib.sha256(raw).hexdigest()}]}
                def ler(url,limite):
                    assert url in (updater.API,base+MANIFEST)
                    return json.dumps(meta).encode() if url==updater.API else raw
                def abrir(url):
                    assert url.startswith(base+"file-")
                    return io.BytesIO((Path("release/incremental")/url[len(base):]).read_bytes())
                with patch.object(updater,"_ler",side_effect=ler),patch.object(updater,"_abrir",side_effect=abrir):
                    release=updater.consultar_incremental(root)
                    assert release.tag==tag
                    b=updater.baixar_incremental(release,root,lambda *_:None,Event())
        else:
            b=stage_fn(root,raw,fetch,lambda *_:None,Event())
        from incremental import verify_slot
        verify_slot(b,raw,"v"+d["version"])
        if VERSION=="1.3.3": assert downloads==[f["path"]], downloads
        token=secrets.token_hex(16)
        oldparent=subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"],creationflags=subprocess.CREATE_NO_WINDOW)
        helper=None
        try:
            helper=subprocess.Popen([str(a/"WinOptimus.exe"),"--apply-incremental",str(oldparent.pid),str(psutil.Process(oldparent.pid).create_time()),b.name,"v"+d["version"],hashlib.sha256(raw).hexdigest(),token],cwd=root)
            wait_for(lambda:(root/"App"/("helper-"+token)).exists() or helper.poll() is not None)
            assert helper.poll() is None, "Auxiliar não iniciou"
            oldparent.terminate();oldparent.wait(10)
            wait_for(lambda:active(root).name=="B" or helper.poll() is not None,60)
            assert active(root).name=="B", "A versão candidata não foi ativada"
            assert helper.wait(15)==0
            assert (root/"Dados/teste.txt").read_text()=="dados"
            assert (root/"Ferramentas/teste.txt").read_text()=="ferramenta"
            print("Migração e ativação incremental com binário real aprovadas:", os.environ.get("WINOPTIMUS_OLD_SETUP","old-release/WinOptimus-Setup.exe"))
        finally:
            if oldparent.poll() is None: oldparent.terminate()
            if helper is not None and helper.poll() is None: helper.terminate()
            for p in psutil.process_iter(["exe"]):
                try:
                    e=p.info.get("exe")
                    if e and Path(e).is_relative_to(root):
                        p.terminate();p.wait(10)
                except psutil.Error: pass
if __name__=="__main__": main()
