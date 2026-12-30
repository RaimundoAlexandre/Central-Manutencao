"""Pure safety regressions and real subprocess protocol, no physical writes."""
import json,sys,tempfile,unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch
import capacidade_flash as f

GUID=r"\\?\Volume{12345678-1234-1234-1234-123456789abc}"+"\\"
def alvo(**kw):
    d=dict(BusType="USB",DiskNumber=1,DriveLetter="E",VolumePath=GUID,Offset=2**20,Size=2**30,DiskSize=2**30+2**20,
        SizeRemaining=2**30-64*2**20,FileSystem="NTFS",IsBoot=False,IsSystem=False,IsOffline=False,IsHidden=False,IsReadOnly=False,
        DiskIsBoot=False,DiskIsSystem=False,DiskIsOffline=False,DiskIsReadOnly=False,DiskIsClustered=False,DiskBootFromDisk=False)
    d.update(kw);return d
def rep(rapido=True,status="ok"):
    a=alvo();p=list(range(a["Offset"],a["DiskSize"],2**24))
    return dict(tool=f.ENGINE,command="probe" if rapido else "test",verdict=dict(status=status,headline="OK"),
        target=dict(mode="file",volume=dict(guid=GUID,extents=[["1",a["Offset"],a["Size"]]]),disk=dict(id="1",bus="USB",size=a["DiskSize"],protected=None)),
        probe=dict(mode="free-space",positions=p,status="o"*len(p),block=4096),tested=a["SizeRemaining"],verify=[dict(tally=dict(ok=a["SizeRemaining"]//512))])
class TestFlash(unittest.TestCase):
    def test_target(self):
        a=alvo();v=f.argumentos(Path("engine.exe"),a,True)
        self.assertEqual(v[1:3],["probe",GUID]);self.assertNotIn("--disk",v);self.assertEqual(f.argumentos(Path("e"),a,False)[1],"test")
    def test_reject(self):
        for bad in (dict(BusType="NVMe"),dict(BusType="SATA"),dict(BusType="Unknown"),dict(BusType="File Backed Virtual"),dict(DiskNumber=0),dict(DriveLetter="C"),dict(VolumePath="E:\\"),dict(VolumePath="\\\\.\\PhysicalDrive1"),dict(Size=-1),dict(DiskIsBoot=True),dict(DiskIsSystem=None),dict(DiskIsReadOnly=True),dict(VhdTeste={"x":1}),dict(IsHidden=True)):
            with self.subTest(bad=bad),self.assertRaises(ValueError):f.argumentos("e",alvo(**bad),True)
    def test_mbr(self):
        a=alvo(IsHidden=None,IsReadOnly=None,DiskPartitionStyle="MBR",VolumeReadOnly=False,MbrType=7,OperationalStatus="Online");f.politica(a,True)
        with self.assertRaises(ValueError):f.politica(dict(a,VolumeReadOnly=None),True)
    def test_fat32(self):
        a=alvo(FileSystem="FAT32");f.politica(a)
        with self.assertRaises(ValueError):f.politica(a,True)
    def test_fresh_policy(self):
        def revalidar(a,politica,**kwargs):politica(dict(a,BusType="NVMe"))
        with patch.object(f,"revalidar",side_effect=revalidar),patch.object(f.subprocess,"Popen") as p:
            with self.assertRaises(ValueError):f.executar_flash(alvo(),True,Event(),lambda *_:None)
            p.assert_not_called()
    def test_result(self):
        self.assertEqual(f.resultado(rep(),0,alvo(),True)["status"],"ok")
        self.assertEqual(f.resultado(rep(False),0,alvo(),False)["status"],"ok")
    def test_zero_coverage_and_incomplete(self):
        r=rep();r["probe"]["status"]="";r["probe"]["positions"]=[]
        with self.assertRaises(ValueError):f.resultado(r,0,alvo(),True)
        r=rep();r["probe"]["positions"]=r["probe"]["positions"][:5];r["probe"]["status"]="ooooo"
        self.assertEqual(f.resultado(r,0,alvo(),True)["status"],"info")
        r=rep(False);r["verify"]=[]
        self.assertEqual(f.resultado(r,0,alvo(),False)["status"],"info")
    def test_refused_and_fake(self):
        self.assertEqual(f.resultado(rep(status="refused"),2,alvo(),True)["status"],"refused")
        r=rep(status="fake");r["probe"]["status"]="a"+r["probe"]["status"][1:]
        self.assertEqual(f.resultado(r,1,alvo(),True)["status"],"fake")
        with self.assertRaises(ValueError):f.resultado(r,0,alvo(),True)
    def test_identity_in_report(self):
        r=rep();r["target"]["disk"]["bus"]="NVMe"
        with self.assertRaises(ValueError):f.resultado(r,0,alvo(),True)
    def test_real_subprocess_protocol(self):
        with tempfile.TemporaryDirectory() as tmp:
            script=Path(tmp)/"engine.py"
            script.write_text("import json\nprint(json.dumps({'type':'started'}),flush=True)\nprint(json.dumps({'type':'progress','phase':'Reading','done':3,'total':4}),flush=True)\nprint("+repr(json.dumps({"type":"result","report":rep()}))+",flush=True)\n")
            seen=[]
            with patch.object(f,"prevalidar_flash",return_value=("volume",100,False)),patch.object(f,"motor",return_value="engine"),patch.object(f,"argumentos",return_value=[sys.executable,str(script)]),patch.object(f,"confirmar_montagem"),patch.object(f,"conferir_pasta_vazia"):
                out=f.executar_flash(alvo(),True,Event(),lambda *a:seen.append(a))
            self.assertEqual(out["status"],"ok");self.assertTrue(any(x[:3]==("Reading",3,4) for x in seen))
    def test_cancelled_residue_is_not_silent(self):
        script="import json; print(json.dumps({'type':'started'})); print("+repr(json.dumps({"type":"result","report":rep(False,"cancelled")}))+"); raise SystemExit(130)"
        with patch.object(f,"prevalidar_flash",return_value=("volume",100,False)),patch.object(f,"motor",return_value="engine"),patch.object(f,"argumentos",return_value=[sys.executable,"-c",script]),patch.object(f,"confirmar_montagem"),patch.object(f,"conferir_pasta_vazia",side_effect=ValueError("Temporary files remain")):
            out=f.executar_flash(alvo(),False,Event(),lambda *_:None)
        self.assertEqual(out["status"],"error");self.assertIn("Limpeza não confirmada",out["mensagem"])
    def test_no_result_is_not_ok(self):
        with patch.object(f,"prevalidar_flash",return_value=("volume",100,False)),patch.object(f,"motor",return_value="engine"),patch.object(f,"argumentos",return_value=[sys.executable,"-c","print('native failure')"]),patch.object(f,"confirmar_montagem"):
            with self.assertRaisesRegex(RuntimeError,"native failure"):f.executar_flash(alvo(),True,Event(),lambda *_:None)
if __name__=="__main__":unittest.main(verbosity=2)
