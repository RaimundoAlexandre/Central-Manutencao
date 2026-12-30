import unittest,tempfile,json,os
from pathlib import Path
from unittest.mock import patch
from threading import Event
from mapa_flash import amostras,fluxo,vivo,final
from capacidade_flash import residuo_flash,executar_flash,ENGINE
from testar_capacidade_flash import alvo
class Mapa(unittest.TestCase):
    def test_positions_and_failures(self):
        m=amostras(160000,[(2000,2100,1),(2000,2100,2),(150000,150100,3)])
        self.assertEqual((m[0],m[2],m[150]),(0,2,3))
        self.assertEqual(m.count(0),158)
        self.assertEqual(amostras(160000,[(2000,2100,3),(2000,2100,2)])[2],3)
    def test_real_events(self):
        a=alvo(DiskSize=160000)
        m=vivo(a,True,dict(phase="Probe pass 1/2: reading",marks=[[2000,2100,"probe-written"],[2000,2100,"probe-verified"],[150000,150100,"probe-error"]]))
        self.assertEqual((m[2],m[150],m.count(0)),(2,3,158))
        self.assertEqual(fluxo(160000,160000,80000,[(1500,1600)])[1],3)
        self.assertEqual(fluxo(160000,160000,80000)[80],1)
    def test_residue(self):
        a=alvo()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"FlashTester";p.mkdir()
            def check():
                with os.scandir(d) as items:return residuo_flash(next(items),a)
            self.assertTrue(check())
            (p/"00001.ftd").write_bytes(b"x");self.assertFalse(check())
            (p/"manifest.json").write_text(json.dumps(dict(tool=ENGINE,mode="file",volume_guid=a["VolumePath"],disk_id="1")));self.assertTrue(check())
            (p/"user.txt").write_bytes(b"keep");self.assertFalse(check())
    def test_consent_required(self):
        with patch("capacidade_flash.prevalidar_flash",return_value=("x",1,True)),patch("capacidade_flash.subprocess.Popen") as proc:
            with self.assertRaisesRegex(ValueError,"confirmação"):executar_flash(alvo(),True,Event(),lambda *_:None)
            proc.assert_not_called()
if __name__=="__main__":unittest.main()
