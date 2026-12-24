"""Regressões do candidato nativo em Windows; usa apenas arquivos temporários."""
import os
import sqlite3
import subprocess
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

import indice_arquivos as index
import indice_rust as native
import indice_mft as mft
import ntfs_indice as ntfs


def rows(db):
    """Ordem de enumeração não faz parte do contrato do buscador."""
    with closing(sqlite3.connect(db)) as conn:
        return conn.execute("SELECT name,path,folded,ext,size,modified FROM entries ORDER BY path").fetchall()


def equivalentes(a, b):
    assert len(a) == len(b), (len(a), len(b))
    for x, y in zip(a, b):
        assert x[:-1] == y[:-1], (x, y)
        assert abs(x[-1] - y[-1]) <= 0.000001, (x, y)


@unittest.skipUnless(os.name=="nt", "Validação do candidato no Windows")
class RustIndex(unittest.TestCase):
    def setUp(self):
        native.carregar()
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/"dados"
        self.root.mkdir()
        for name in ("relatório.TXT","Straße.txt","arquivo-sem-extensão",".perfil","ação.pdf"):
            (self.root/name).write_bytes(b"fixture")
        sub=self.root/"sub"
        sub.mkdir()
        (sub/"relatório.txt").write_bytes(b"metadados")
        for name in ("$Recycle.Bin","System Volume Information"):
            d=self.root/name;d.mkdir()
            (d/"excluido.txt").write_bytes(b"fixture")
        self.python_db=self.base/"python.sqlite"
        self.rust_db=self.base/"rust.sqlite"

    def test_equivalencia_e_filtros(self):
        for engine, dest in (("python",self.python_db),("rust",self.rust_db)):
            self.assertEqual(index.montar(self.root,dest,Event(),engine=engine),(6,0))
        equivalentes(rows(self.python_db),rows(self.rust_db))
        for q,filters in (("strasse",{}),("relatório",{"extension":".txt"}),("",{"min_size":8})):
            a=index.consultar([self.python_db],q,details=True,**filters)[0]
            b=index.consultar([self.rust_db],q,details=True,**filters)[0]
            equivalentes(sorted(a),sorted(b))

    def test_reconciliacao_e_cancelamento(self):
        index.montar(self.root,self.rust_db,Event(),engine="rust")
        baseline=rows(self.rust_db)
        (self.root/"ação.pdf").unlink()
        (self.root/"novo.txt").write_bytes(b"novo")
        stop=Event();stop.set()
        self.assertIsNone(index.montar(self.root,self.rust_db,stop,engine="rust"))
        self.assertEqual(rows(self.rust_db),baseline)
        # Identidade inválida não publica alterações.
        with self.assertRaises(RuntimeError):
            index.montar(self.root,self.rust_db,Event(),valid=lambda:False,engine="rust")
        self.assertEqual(rows(self.rust_db),baseline)
        index.montar(self.root,self.rust_db,Event(),engine="rust")
        self.assertEqual(len(rows(self.rust_db)),6)
        self.assertIn("novo.txt",[r[0] for r in rows(self.rust_db)])

    def test_fallback_atomicidade(self):
        def falhar(root,db,table,stop,progress,snapshot=None,**kwargs):
            db.execute(f"INSERT INTO {table}(name,path,folded,ext,size,modified) VALUES(?,?,?,?,?,?)",
                       ("residuo","residuo","residuo","",0,0))
            db.commit()
            raise native.MotorNativoIndisponivel("fixture de falha após lote")
        index.montar(self.root,self.python_db,Event(),engine="python")
        notices=[]
        with patch.object(mft,"scan",side_effect=falhar), patch.dict(os.environ, {"WINOPTIMUS_INDEX_ENGINE":"batch-auto"}):
            self.assertEqual(index.montar(self.root,self.rust_db,Event(),notice=notices.append),(6,0))
        self.assertTrue(any("Python" in x for x in notices))
        equivalentes(rows(self.python_db),rows(self.rust_db))
        self.assertFalse(self.rust_db.with_suffix(".building").exists())

    def test_batch_padrao(self):
        """Confirma seleção nativa por padrão, sem abrir a MFT, com resultado equivalente."""
        index.montar(self.root,self.python_db,Event(),engine="python")
        with patch.dict(os.environ):
            os.environ.pop("WINOPTIMUS_INDEX_ENGINE",None)
            with patch.object(mft,"scan",wraps=mft.scan) as scan:
                notices=[]
                self.assertEqual(index.montar(self.root,self.rust_db,Event(),notice=notices.append),(6,0))
                self.assertTrue(scan.call_args.kwargs["batch_only"])
                self.assertFalse(any("reiniciando" in x for x in notices),notices)
        equivalentes(rows(self.python_db),rows(self.rust_db))

    def test_quatro_leitores_e_cache(self):
        """Paralelo e leitor único produzem os mesmos caminhos e metadados."""
        from functools import partial
        for i in range(12):
            folder=self.root/f"pasta-{i}";folder.mkdir()
            for j in range(8):(folder/f"relatório-{j}.txt").touch()
        profile=self.root/"perfil"
        with patch.dict(os.environ,{"LOCALAPPDATA":str(profile)}):
            cache=index.cache();cache.mkdir(parents=True)
            (cache/"excluido.sqlite").touch()
            (self.root/"atalho.LNK").touch()
            index.montar(self.root,self.python_db,Event(),engine="python")
            one=self.base/"um-leitor.sqlite"
            index._montar(self.root,one,Event(),lambda _:None,lambda:True,
                          scan=partial(mft.scan,batch_only=True,threads=1))
            index.montar(self.root,self.rust_db,Event(),engine="batch")
            equivalentes(rows(self.python_db),rows(one))
            equivalentes(rows(self.python_db),rows(self.rust_db))
            self.assertFalse(index.consultar([self.rust_db],"atalho")[0])
            self.assertFalse(index.consultar([self.rust_db],"excluido")[0])

    def test_cancelar_entre_lotes(self):
        for i in range(4100):
            (self.root/f"lote-{i}.txt").touch()
        for engine in ("rust","batch"):
            ev=Event()
            self.assertIsNone(index.montar(self.root,self.rust_db,ev,progress=lambda _:ev.set(),engine=engine))
            self.assertFalse(self.rust_db.exists())
            self.assertFalse(self.rust_db.with_suffix(".building").exists())

    def test_junction_nao_percorrida(self):
        outside=self.base/"externo";outside.mkdir()
        (outside/"fora.txt").touch()
        junction=self.root/"junction"
        r=subprocess.run(["cmd","/c","mklink","/J",str(junction),str(outside)],capture_output=True)
        if r.returncode:self.skipTest("Não foi possível criar junction de teste.")
        try:
            self.assertEqual(index.montar(self.root,self.rust_db,Event(),engine="rust"),(6,0))
            self.assertNotIn("fora.txt",[x[0] for x in rows(self.rust_db)])
        finally:
            os.rmdir(junction)

    def test_usn_diagnostico_sem_varredura_desnecessaria(self):
        index.montar(self.root,self.rust_db,Event(),engine="python")
        aviso=[]
        with patch.object(index,"_journal_refresh",side_effect=ntfs.Unsupported("Diário recriado")),patch.object(index,"_refresh") as scan:
            self.assertIsNone(index.montar(self.root,self.rust_db,Event(),engine="auto",auto=True,notice=aviso.append))
            scan.assert_not_called()
        self.assertTrue(any("Diário recriado" in x for x in aviso))


if __name__=="__main__":
    unittest.main()
