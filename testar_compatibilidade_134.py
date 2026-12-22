"""Executa fonte autêntica da versão 1.3.4, sem alterar o sistema."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

import incremental as atual
from gerar_incremental import build
from versao import VERSION, REPO

# IDs Git dos arquivos lidos diretamente da tag pública v1.3.4.
LEGACY = {
    "incremental.py": "f14cc7a71cc4def6b854a8e01435c3ccb3c1a94e",
    "atualizador.py": "b1241ba062e69af759323b872ea41c9e8d092c8c",
    "versao.py": "40678de0d55c7ccf323315b4d6af0115b86227dc",
}

def carregar_antigo(nome, pasta):
    filename=nome+".py"
    path=Path(pasta)/filename
    data=path.read_bytes()
    if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=LEGACY[filename]:
        raise ValueError("Código da 1.3.4 não corresponde à tag: "+filename)
    alias="_winoptimus_134_"+nome
    spec=importlib.util.spec_from_file_location(alias,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[alias]=module
    spec.loader.exec_module(module)
    return module

class Compatibilidade134(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pasta=os.environ["WINOPTIMUS_134_SOURCE"]
        cls.old=carregar_antigo("incremental",pasta)
        cls.version=carregar_antigo("versao",pasta)
        with patch.dict(sys.modules,{"versao":cls.version,"incremental":cls.old}):
            cls.updater=carregar_antigo("atualizador",pasta)

    def test_atualizacao_direta(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"instalado";a=root/"App/A"
            (a/"_internal").mkdir(parents=True)
            (a/"WinOptimus.exe").write_bytes(b"WinOptimus 1.3.4")
            (a/"_internal/comum.dll").write_bytes(b"reutilizar")
            (a.parent/"current.txt").write_text("A","ascii")
            (root/"Dados").mkdir();(root/"Dados/preferencias").write_bytes(b"preservar")
            (root/"Ferramentas").mkdir();(root/"Ferramentas/exemplo").write_bytes(b"ferramenta")
            candidate=Path(tmp)/"candidate"
            (candidate/"_internal").mkdir(parents=True)
            (candidate/"WinOptimus.exe").write_bytes(b"WinOptimus candidato")
            (candidate/"_internal/comum.dll").write_bytes(b"reutilizar")
            (candidate/"_internal/novo.dll").write_bytes(b"novo")
            out=Path(tmp)/"release";build(candidate,out)
            raw=(out/atual.MANIFEST).read_bytes()
            tag="v"+VERSION
            base=f"https://github.com/{REPO}/releases/download/{tag}/"
            digest=hashlib.sha256(raw).hexdigest()
            metadata={"tag_name":tag,"draft":False,"prerelease":False,"assets":[{"name":atual.MANIFEST,
                "state":"uploaded","browser_download_url":base+atual.MANIFEST,"digest":"sha256:"+digest}]}
            manifest=atual.parse(raw,tag)
            calls=[]
            def ler(url,limit):
                return json.dumps(metadata).encode() if url==self.updater.API else raw
            def abrir(url):
                self.assertTrue(url.startswith(base))
                name=url[len(base):];calls.append(name)
                return io.BytesIO((out/name).read_bytes())
            with patch.dict(sys.modules,{"versao":self.version,"incremental":self.old}),patch.object(self.updater,"_ler",side_effect=ler),patch.object(self.updater,"_abrir",side_effect=abrir):
                release=self.updater.consultar_incremental(root)
                self.assertEqual(release.tag,tag)
                b=self.updater.baixar_incremental(release,root,lambda *_:None,Event())
                self.assertEqual(self.old.verify_slot(b,raw,tag),manifest)
                atual.verify_slot(b,raw,tag)
                expected={"file-"+f["blob"]+".bin" for f in manifest["files"] if f["path"]!="_internal/comum.dll"}
                self.assertEqual(set(calls),expected)
                self.assertEqual(len(calls),len(expected))
                self.assertEqual(atual.active(root),a)
                atual.atomic(a.parent/"current.txt",b"B\n")
                self.assertEqual(atual.active(root),b)
                self.assertEqual((root/"Dados/preferencias").read_bytes(),b"preservar")
                self.assertEqual((root/"Ferramentas/exemplo").read_bytes(),b"ferramenta")
                # A versão antiga deve recusar manifesto com digest divergente.
                metadata["assets"][0]["digest"]="sha256:"+"0"*64
                with self.assertRaises(self.updater.AtualizacaoErro):self.updater.consultar_incremental(root)

if __name__=="__main__":unittest.main()
