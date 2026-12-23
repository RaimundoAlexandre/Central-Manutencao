import hashlib,json,tempfile,unittest,zlib
from pathlib import Path
from threading import Event
from incremental import MANIFEST,active,atomic,parse,stage,verify_slot

def entry(path,data):
    blob=zlib.compress(data,6)
    return dict(path=path,size=len(data),sha256=hashlib.sha256(data).hexdigest(),blob=hashlib.sha256(blob).hexdigest(),packed=len(blob)),blob

class Incremental(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        a=self.root/"App/A"; (a/"_internal").mkdir(parents=True)
        (a/"WinOptimus.exe").write_bytes(b"old")
        (a/"_internal/reuse.dll").write_bytes(b"same")
        (a/"_internal/obsolete.dll").write_bytes(b"obsolete")
        (a.parent/"current.txt").write_text("A")
        (self.root/"Dados").mkdir()
        (self.root/"Dados/prefs").write_bytes(b"user")
        (self.root/"Ferramentas").mkdir()
        (self.root/"Ferramentas/tool.exe").write_bytes(b"tool")
        self.files=[]; self.blobs={}
        for n,d in [("WinOptimus.exe",b"new"),("_internal/reuse.dll",b"same"),("_internal/add.dll",b"extra")]:
            f,b=entry(n,d);self.files.append(f);self.blobs[f["blob"]]=b
        self.raw=json.dumps(dict(protocol=1,version="1.3.5",files=self.files)).encode()
    def test_stage_and_activate(self):
        calls=[]
        def fetch(f,report):
            calls.append(f["path"]);return self.blobs[f["blob"]]
        b=stage(self.root,self.raw,fetch,lambda *_:None,Event())
        self.assertEqual(calls,["WinOptimus.exe","_internal/add.dll"])
        self.assertEqual(active(self.root).name,"A")
        verify_slot(b,self.raw,"v1.3.5")
        self.assertFalse((b/"_internal/obsolete.dll").exists())
        atomic(b.parent/"current.txt",b"B\n")
        self.assertEqual(active(self.root).name,"B")
        self.assertEqual((b.parent/"A/WinOptimus.exe").read_bytes(),b"old")
        self.assertEqual((self.root/"Dados/prefs").read_bytes(),b"user")
        self.assertEqual((self.root/"Ferramentas/tool.exe").read_bytes(),b"tool")
    def test_corruption_and_cancel(self):
        with self.assertRaises(ValueError): stage(self.root,self.raw,lambda *_:b"x",lambda *_:None,Event())
        self.assertEqual(active(self.root).name,"A")
        e=Event();e.set()
        with self.assertRaises(InterruptedError): stage(self.root,self.raw,lambda *_:b"x",lambda *_:None,e)
        self.assertEqual(active(self.root).name,"A")
    def test_paths(self):
        for path in ("../Dados/prefs","_internal/../evil","_internal/COM1.dll","_internal/COM¹.dll","_internal/CONIN$.dll","_internal/CONOUT$","_internal/CON .dll","_internal/C:bad","Ferramentas/x.exe"):
            bad=dict(self.files[1],path=path)
            with self.assertRaises(ValueError): parse(json.dumps(dict(protocol=1,version="1.3.5",files=[self.files[0],bad])).encode())
    def test_cancelamento_tardio_preserva_ativo(self):
        e=Event()
        def progress(*_):
            # A última notificação chega depois do último arquivo recebido.
            if calls[-1]=="_internal/add.dll":e.set()
        calls=[]
        def fetch(f,_):
            calls.append(f["path"]);return self.blobs[f["blob"]]
        with self.assertRaises(InterruptedError):stage(self.root,self.raw,fetch,progress,e)
        self.assertEqual(active(self.root).name,"A")
        self.assertFalse((self.root/"App/B").exists())
        self.assertEqual((self.root/"App/A/WinOptimus.exe").read_bytes(),b"old")
    def test_manifesto_ambiguo_e_ponteiro_excedente(self):
        for protocol,files in [(True,self.files),(1,[self.files[0],dict(self.files[1],path="_internal/A/a.dll"),dict(self.files[2],path="_internal/a/b.dll")])]:
            with self.assertRaises(ValueError):parse(json.dumps(dict(protocol=protocol,version="1.3.5",files=files)).encode())
        (self.root/"App/current.txt").write_bytes(b"A"+b" "*100)
        with self.assertRaises(ValueError):active(self.root)
    def test_generations_independent(self):
        b=stage(self.root,self.raw,lambda f,_:self.blobs[f["blob"]],lambda *_:None,Event())
        (b/"_internal/reuse.dll").write_bytes(b"changed")
        self.assertEqual((self.root/"App/A/_internal/reuse.dll").read_bytes(),b"same")
    def test_unexpected_file_and_manifest(self):
        b=stage(self.root,self.raw,lambda f,_:self.blobs[f["blob"]],lambda *_:None,Event())
        extra=b/"_internal/unexpected.dll";extra.write_bytes(b"extra")
        with self.assertRaises(ValueError):verify_slot(b,self.raw)
        extra.unlink()
        (b/MANIFEST).unlink()
        with self.assertRaises(ValueError):verify_slot(b,self.raw)
    def test_streaming_unpack(self):
        from incremental import unpack
        data=b"A"*(3*1024*1024+17)
        f,blob=entry("WinOptimus.exe",data)
        p=self.root/"stream"
        unpack(blob,p,f)
        self.assertEqual(p.read_bytes(),data)
        bad=dict(f,size=1)
        with self.assertRaises(ValueError):unpack(blob,self.root/"bad",bad)
        trailing=blob+b"x";bad=dict(f,packed=len(trailing),blob=hashlib.sha256(trailing).hexdigest())
        with self.assertRaises(ValueError):unpack(trailing,self.root/"trailing",bad)
    def test_candidate_corrupt(self):
        b=stage(self.root,self.raw,lambda f,_:self.blobs[f["blob"]],lambda *_:None,Event())
        (b/"WinOptimus.exe").write_bytes(b"bad")
        with self.assertRaises(ValueError): verify_slot(b,self.raw)
        self.assertEqual(active(self.root).name,"A")
class PoliticaVersoes(unittest.TestCase):
    def test_tres_versoes_estaveis_sem_casos_especiais(self):
        from testar_atualizacoes import anteriores
        tags=["v1.3.4","v1.3.9","v1.3.12","v1.3.13","v1.3.14",
              "v1.3.15","v1.3.16","v1.4.0-beta"]
        self.assertEqual(anteriores(tags,"1.3.13"),[])
        self.assertEqual(anteriores(tags,"1.3.14"),["v1.3.13"])
        self.assertEqual(anteriores(tags,"1.3.15"),["v1.3.14","v1.3.13"])
        self.assertEqual(anteriores(tags,"1.4.0"),["v1.3.16","v1.3.15","v1.3.14"])

if __name__=="__main__": unittest.main()
