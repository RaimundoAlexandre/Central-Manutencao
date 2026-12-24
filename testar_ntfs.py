"""Regressões do NTFS, sem necessidade de Windows para testes de protocolo."""
from contextlib import contextmanager, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
import os
import sqlite3
import struct
import unittest
from uuid import uuid4
import ntfs_indice as ntfs
import indice_arquivos as index

def record(ref,parent,name,reason=0,attrs=0,usn=10):
    raw=name.encode("utf-16-le")
    length=(60+len(raw)+7)//8*8
    return struct.pack("<IHHQQqqIIIIHH",length,2,0,ref,parent,usn,0,reason,0,0,attrs,len(raw),60)+raw+b"\0"*(length-60-len(raw))

class NTFS(unittest.TestCase):
    def test_parser(self):
        r=list(ntfs.records(struct.pack("<Q",99)+record(6,5,"ação.pdf",0x100)))
        self.assertEqual(r,[ntfs.Record(6,5,10,0x100,0,"ação.pdf")])
        for bad in (b"",b"\0"*9,struct.pack("<Q",9)+record(6,5,"file")[:-1],
                    struct.pack("<Q",9)+record(6,5,"../file")):
            with self.assertRaises(ntfs.Unsupported):list(ntfs.records(bad))

    def test_preview(self):
        with TemporaryDirectory() as d:
            root=Path(d);folder=root/"docs";folder.mkdir();(folder/"relatório.pdf").write_bytes(b"abc")
            class Fake:
                def enumerate(self,stop):
                    return iter([ntfs.Record(9,5,0,0,ntfs.DIR,"docs"),ntfs.Record(10,9,0,0,0,"relatório.pdf"),
                                 ntfs.Record(11,9,0,0,0,"relatório-ausente.pdf"),
                                 ntfs.Record(12,5,0,0,ntfs.DIR|ntfs.REPARSE,"junction"),
                                 ntfs.Record(13,12,0,0,0,"relatório.pdf")])
            @contextmanager
            def vol(_):yield Fake()
            with patch.object(ntfs,"volume",vol):
                rows,more,used=ntfs.preview(root,"relatório",{"extension":".pdf","min_size":2},Event())
                self.assertEqual(rows[0][:3],("relatório.pdf",str(folder/"relatório.pdf"),3))
                self.assertEqual(len(rows),1);self.assertFalse(more);self.assertTrue(used)
                self.assertFalse(ntfs.preview(root,"relatório",{"min_size":4},Event())[0])

    def test_selective_and_case_rename(self):
        with TemporaryDirectory() as d:
            root=Path(d);(root/"Novo.txt").write_text("x")
            class Fake:
                def parent_path(self,_):return root
            v=Fake();v.root=root
            changes=[ntfs.Record(6,5,1,0x1000,0,"novo.txt"),ntfs.Record(6,5,2,0x2000,0,"Novo.txt")]
            self.assertEqual(dict(ntfs.updates(v,changes,Event()))[str(root/"novo.txt")],None)
            self.assertIsNotNone(dict(ntfs.updates(v,changes,Event()))[str(root/"Novo.txt")])
            with self.assertRaises(ntfs.Unsupported):ntfs.updates(v,[ntfs.Record(6,5,1,0x2000,ntfs.DIR,"dir")],Event())
            with self.assertRaises(ntfs.Unsupported):ntfs.updates(v,[ntfs.Record(6,5,1,0x10000,0,"Novo.txt")],Event())

    def test_journal_commit_fallback(self):
        with TemporaryDirectory() as d:
            root=Path(d)/"files";root.mkdir();a=root/"antigo.txt";a.write_text("abc")
            db=Path(d)/"index.sqlite"
            first=ntfs.Checkpoint(23,0,10,0)
            with patch.object(index,"_checkpoint",return_value=first):index.montar(root,db,Event())
            b=root/"novo.txt";a.rename(b)
            class Fake:
                def changes(self,p,stop):
                    if p.next!=10:raise ntfs.Unsupported("Diário recriado")
                    return ntfs.Checkpoint(23,0,20,0),[ntfs.Record(6,5,11,0x1000,0,a.name),ntfs.Record(6,5,12,0x2000,0,b.name)]
                def parent_path(self,_):return root
            v=Fake();v.root=root
            @contextmanager
            def vol(_):yield v
            with patch.object(ntfs,"volume",vol),patch.object(index,"_scan",side_effect=AssertionError("Não deve varrer")):
                self.assertEqual(index.montar(root,db,Event()),(1,0))
            self.assertEqual(index.consultar([db],"novo")[0],[(b.name,str(b))])
            self.assertFalse(index.consultar([db],"antigo")[0])
            (root/"extra.txt").write_text("x")
            with patch.object(ntfs,"volume",vol),patch.object(index,"_checkpoint",return_value=None):
                self.assertIsNone(index.montar(root,db,Event(),auto=True))
                self.assertFalse(index.consultar([db],"extra")[0])
                self.assertEqual(index.montar(root,db,Event()),(2,0))
            self.assertEqual(index.consultar([db],"extra")[0],[("extra.txt",str(root/"extra.txt"))])

    def test_localized_directory_reconciliation(self):
        """Renomear uma pasta não obriga a ler novamente irmãos intactos."""
        with TemporaryDirectory() as d:
            base=Path(d);root=base/"files";root.mkdir()
            old=root/"antes";old.mkdir();(old/"arquivo.txt").touch()
            other=root/"intacto";other.mkdir();(other/"fixo.txt").touch()
            dest=base/"index.sqlite"
            cp=ntfs.Checkpoint(23,0,10,0)
            with patch.object(index,"_checkpoint",return_value=cp):index.montar(root,dest,Event())
            new=root/"depois";old.rename(new)
            (new/"extra.txt").touch()
            class Fake:
                def changes(self,p,stop):
                    return ntfs.Checkpoint(23,0,20,0),[
                        ntfs.Record(9,5,11,ntfs.RENAME_OLD,ntfs.DIR,"antes"),
                        ntfs.Record(9,5,12,ntfs.RENAME_NEW,ntfs.DIR,"depois"),
                        ntfs.Record(10,9,13,ntfs.DIR_CREATE,0,"extra.txt")]
                def parent_path(self,ref):
                    if ref!=5:raise AssertionError("Eventos internos não precisam resolver pai")
                    return root
            v=Fake();v.root=root
            @contextmanager
            def vol(_):yield v
            original=index._scan
            scanned=[]
            def scan(folder,*args,**kwargs):
                scanned.append(folder)
                return original(folder,*args,**kwargs)
            with patch.object(ntfs,"volume",vol),patch.object(index,"_scan",side_effect=scan),patch.object(index,"_refresh",side_effect=AssertionError("Varredura integral")):
                self.assertEqual(index.montar(root,dest,Event()),(3,0))
            self.assertEqual(scanned,[new])
            self.assertFalse(index.consultar([dest],"arquivo",details=True)[0][0][1].startswith(str(old)))
            self.assertEqual(index.consultar([dest],"fixo")[0],[("fixo.txt",str(other/"fixo.txt"))])
            with self.assertRaises(ntfs.Unsupported):
                ntfs.structural_updates(v,[ntfs.Record(9,5,11,ntfs.RENAME_OLD,ntfs.DIR,"antes")],Event())

    def test_reparse_localizado(self):
        """Reparse não resgata caminhos antigos nem obriga varredura de irmãos."""
        with TemporaryDirectory() as d:
            base=Path(d);root=base/"files";root.mkdir()
            folder=root/"mudou";folder.mkdir();(folder/"antigo.txt").touch()
            sibling=root/"intacto";sibling.mkdir();(sibling/"fixo.txt").touch()
            dest=base/"index.sqlite"
            cp=ntfs.Checkpoint(23,0,10,0)
            with patch.object(index,"_checkpoint",return_value=cp):
                index.montar(root,dest,Event(),engine="python")
            (folder/"antigo.txt").unlink();folder.rmdir()
            outside=base/"fora";outside.mkdir();(outside/"externo.txt").touch()
            if os.name=="nt":
                import subprocess
                cmd=subprocess.run(["cmd","/c","mklink","/J",str(folder),str(outside)],capture_output=True)
                if cmd.returncode:self.skipTest("Junction de teste indisponível")
            else:
                folder.symlink_to(outside,target_is_directory=True)
            class Fake:
                reparse=True
                def changes(self,p,stop):
                    return ntfs.Checkpoint(23,0,p.next+10,0),[
                        ntfs.Record(9,5,p.next+1,ntfs.REPARSE_CHANGE,
                                    ntfs.DIR | (ntfs.REPARSE if self.reparse else 0),"mudou")]
                def parent_path(self,ref):
                    if ref!=5:raise AssertionError("Pai inesperado")
                    return root
            v=Fake();v.root=root
            @contextmanager
            def vol(_):yield v
            try:
                with patch.object(ntfs,"volume",vol),patch.object(index,"_refresh",side_effect=AssertionError("Varredura integral")):
                    self.assertEqual(index.montar(root,dest,Event(),engine="python"),(1,0))
                    self.assertFalse(index.consultar([dest],"antigo")[0])
                    self.assertFalse(index.consultar([dest],"externo")[0])
                    self.assertTrue(index.consultar([dest],"fixo")[0])
                    if os.name=="nt":os.rmdir(folder)
                    else:folder.unlink()
                    folder.mkdir();(folder/"novo.txt").touch();v.reparse=False
                    self.assertEqual(index.montar(root,dest,Event(),engine="python"),(2,0))
                    self.assertTrue(index.consultar([dest],"novo")[0])
                for unsafe in (0x800,0x10000):
                    with self.assertRaises(ntfs.Unsupported):
                        ntfs.structural_updates(v,[ntfs.Record(9,5,31,unsafe,ntfs.DIR,"mudou")],Event())
            finally:
                if folder.is_symlink():folder.unlink()
                elif os.name=="nt" and folder.is_junction():os.rmdir(folder)

    def test_filtros_cache_atalhos(self):
        """Exclui somente cache próprio; esconde atalhos também na consulta parcial."""
        with TemporaryDirectory() as d:
            base=Path(d);root=base/"arquivos";root.mkdir()
            profile=root/"perfil"
            with patch.dict(os.environ,{"LOCALAPPDATA":str(profile)}):
                cache=index.cache();cache.mkdir(parents=True)
                (cache/"segredo-cache.txt").touch()
                other=root/"outro"/"IndiceArquivos";other.mkdir(parents=True)
                (other/"visivel.txt").touch()
                (root/"visivel.LNK").touch();(root/"visivel.url").touch()
                dest=base/"index.sqlite"
                self.assertEqual(index.montar(root,dest,Event(),engine="python"),(3,0))
                self.assertEqual(index.consultar([dest],"visivel")[0],[("visivel.txt",str(other/"visivel.txt"))])
                self.assertFalse(index.consultar([dest],"segredo-cache")[0])
                self.assertFalse(index.consultar([dest],"",extension=".lnk")[0])
                self.assertEqual(index.consultar([dest],"visivel",partial=True)[0],[("visivel.txt",str(other/"visivel.txt"))])
                class Fake:
                    def parent_path(self,ref):return cache
                v=Fake();v.root=root
                self.assertEqual(ntfs.updates(v,[ntfs.Record(6,5,11,1,0,"segredo-cache.txt")],Event()),[])

    def test_migrar_politica_preserva_checkpoint(self):
        """Índice 2 recebe a exclusão sem ler novamente a unidade inteira."""
        with TemporaryDirectory() as d:
            base=Path(d);root=base/"files";root.mkdir()
            (root/"normal.txt").touch()
            with patch.dict(os.environ,{"LOCALAPPDATA":str(root/"perfil")}):
                folder=index.cache();folder.mkdir(parents=True)
                dest=base/"index.sqlite"
                cp=ntfs.Checkpoint(23,0,10,0)
                with patch.object(index,"_checkpoint",return_value=cp):
                    index.montar(root,dest,Event(),engine="python")
                with closing(sqlite3.connect(dest)) as db, db:
                    db.execute("INSERT INTO entries(name,path,folded,ext,size,modified) VALUES(?,?,?,?,?,?)",
                               ("cache.txt",str(folder/"cache.txt"),"cache.txt",".txt",0,0))
                    db.execute("UPDATE meta SET total=2")
                    db.execute("PRAGMA user_version=2")
                index._upgrade_policy(dest,Event(),lambda:True)
                with closing(sqlite3.connect(dest)) as db:
                    self.assertEqual(index._load_checkpoint(db).next,10)
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],3)
                self.assertEqual(index.estado(dest)[1],1)
                self.assertFalse(index.consultar([dest],"cache")[0])
                self.assertTrue(index.consultar([dest],"normal")[0])

    def test_redirected_cache_refused(self):
        with TemporaryDirectory() as d:
            root=Path(d);files=root/"files";files.mkdir()
            target=root/"target.sqlite";target.write_bytes(b"preservar")
            dest=root/"index.sqlite"
            try:dest.symlink_to(target)
            except OSError:self.skipTest("Criação de links indisponível")
            with self.assertRaises(OSError):index.montar(files,dest,Event())
            self.assertEqual(target.read_bytes(),b"preservar")

    def test_partial_query(self):
        with TemporaryDirectory() as d:
            dest=Path(d)/"index.sqlite"
            with closing(sqlite3.connect(dest.with_suffix(".building"))) as db, db:
                index._schema(db);db.execute("DROP TRIGGER entries_ai")
                db.execute("INSERT INTO entries(name,path,folded,ext,size,modified) VALUES(?,?,?,?,?,?)",("Teste.txt","x","teste.txt",".txt",10,1))
                db.execute("INSERT INTO meta VALUES(?,?,?)",(1,1,0))
            self.assertEqual(index.consultar_parcial([dest],"teste")[0],[("Teste.txt","x",10,1)])
            dest.with_suffix(".building").unlink()

@unittest.skipUnless(os.name=="nt" and os.environ.get("WINOPTIMUS_TEST_NTFS_NATIVE")=="1", "Teste nativo opcional, requer Windows e NTFS")
class NativeNTFS(unittest.TestCase):
    def test_existing_journal_and_mft(self):
        with TemporaryDirectory(prefix="WinOptimus-NTFS-") as d:
            folder=Path(d).resolve();root=Path(folder.anchor)
            try:
                v=ntfs.Volume(root)
            except (OSError,ntfs.Unsupported) as exc:
                self.skipTest(f"Acesso ao volume indisponível: {exc}")
            try:
                try:start=v.checkpoint()
                except (OSError,ntfs.Unsupported) as exc:self.skipTest(f"Diário existente indisponível: {exc}")
                file=folder/(uuid4().hex+".txt");file.write_bytes(b"WinOptimus")
                _,changes=v.changes(start,Event())
                matches=[r for r in changes if r.name==file.name]
                self.assertTrue(matches,"Arquivo temporário ausente das mudanças USN")
                self.assertEqual(v.parent_path(matches[-1].parent),folder)
                found=False;stop=Event()
                for r in v.enumerate(stop):
                    if r.name==file.name and r.ref==matches[-1].ref:
                        found=True;stop.set();break
                self.assertTrue(found,"Arquivo temporário ausente da MFT")
            finally:v.close()

if __name__=="__main__":unittest.main()
