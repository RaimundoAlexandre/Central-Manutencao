"""Ensaios sem gravação em disco real; verifica lógica, rollback e adaptador Win32."""
import ctypes as C
import copy
import os
import struct
from threading import Event
from unittest import TestCase,main,skipUnless
from unittest.mock import Mock,patch
import capacidade_rapida as q
import capacidade_disco as cap

def alvo(**kw):
    d=dict(BusType="USB",DriveLetter="E",DiskNumber=1,PartitionNumber=1,Offset=2**20,
           Size=2*q.MARGEM+16*4096,DiskSize=2**28,DiskPath="usb-path",DiskUniqueId="usb-id",
           VolumePath="\\\\?\\Volume{12345678-1234-1234-1234-123456789abc}\\",
           DiskBootFromDisk=False,DiskIsClustered=False,DiskPartitionStyle="MBR",
           DiskIsBoot=False,DiskIsSystem=False,DiskIsOffline=False,DiskIsReadOnly=False,
           IsBoot=False,IsSystem=False,IsOffline=False,IsHidden=False,IsReadOnly=False)
    d.update(kw);return d

def descritores(a,logical=512,physical=4096,desloc=0,**kw):
    ext=struct.pack("<I4xI4xqq",1,a["DiskNumber"],a["Offset"],a["Size"])
    numero=struct.pack("<III",7,a["DiskNumber"],a["PartitionNumber"])
    device=bytearray(36);struct.pack_into("<II",device,0,36,36);struct.pack_into("<I",device,28,7)
    alignment=struct.pack("<7I",28,28,0,0,logical,physical,desloc)
    length=struct.pack("<q",a["Size"])
    return [ext,numero,bytes(device),alignment,length]

class Limites(TestCase):
    def test_576_amostras_sem_repeticao_em_32_gib(self):
        tamanho=32*2**30
        for bloco in (4096,8192,65536):
            with self.subTest(bloco=bloco):
                pos=q.amostrar(tamanho,bloco)
                self.assertEqual(len(pos),576);self.assertEqual(len(set(pos)),576)
                self.assertTrue(all(i%bloco==0 and q.MARGEM<=i<=tamanho-q.MARGEM-bloco for i in pos))
                self.assertLess(tamanho-pos[-1],q.MARGEM+2*bloco)
    def test_recusa_geometria_invalida(self):
        for args in ((0,4096),(-1,4096),(2**63,4096),(2*2**20,4096),(2**30,5000),(2**30,512),(2**30,2**17)):
            with self.subTest(args=args),self.assertRaises(ValueError):q.amostrar(*args)
    def test_pequeno_sem_duplicatas(self):
        p=q.amostrar(2*q.MARGEM+2*4096,4096);self.assertEqual(len(p),2)
    def test_alvos_criticos_rejeitados(self):
        cases=[dict(BusType=b) for b in ("SATA","NVMe","RAID","File Backed Virtual","Unknown","Virtual","iSCSI")]
        cases += [dict(DriveLetter="C"),dict(DiskNumber=0),dict(VhdTeste={"fake":1}),dict(DiskPath=None),dict(VolumePath="E:\\"),dict(Offset=-1),dict(DiskSize=1),dict(Size=True)]
        for k in ("DiskBootFromDisk","DiskIsClustered","DiskIsBoot","DiskIsSystem","DiskIsOffline","DiskIsReadOnly","IsBoot","IsSystem","IsOffline"):
            cases.extend([{k:True},{k:None}])
        cases.extend([dict(IsHidden=True),dict(IsReadOnly=True),dict(IsHidden=None),dict(IsReadOnly=None),dict(VolumeReadOnly=True)])
        for kw in cases:
            with self.subTest(kw=kw),self.assertRaises(ValueError):q.exigir_alvo(alvo(**kw))
    def test_fallback_mbr_de_1419_preservado(self):
        a=alvo(IsHidden=None,IsReadOnly=None,MbrType=7,OperationalStatus="Online",VolumeReadOnly=False)
        q.exigir_alvo(a)
        with self.assertRaises(ValueError):q.exigir_alvo(a|{"DiskPartitionStyle":"GPT"})
    def test_native_geom_ok(self):
        a=alvo();self.assertEqual(q.validar_descritores(a,*descritores(a)),(a["Size"],4096,4096))
        for l,p in ((512,8192),(4096,4096),(512,512)):
            with self.subTest(l=l,p=p):self.assertEqual(q.validar_descritores(a,*descritores(a,l,p))[1],max(4096,p))
    def test_native_recusa_bus_extent_particao_tamanho_desalinhado(self):
        a=alvo()
        for indice,repl in ((0,b"\0"*32),(0,struct.pack("<I4xI4xqq",2,1,a["Offset"],a["Size"])),
            (0,struct.pack("<I4xI4xqq",1,0,a["Offset"],a["Size"])),(1,struct.pack("<III",7,1,2)),
            (2,struct.pack("<II20xII",36,36,17,0)),(3,struct.pack("<7I",28,28,0,0,512,4096,512)),
            (3,struct.pack("<7I",28,28,0,0,512,0,0)),(4,struct.pack("<q",a["Size"]+4096))):
            with self.subTest(indice=indice),self.assertRaises(ValueError):
                d=descritores(a);d[indice]=repl;q.validar_descritores(a,*d)
    def test_prevalidacao_recusa_sem_escrever(self):
        a=alvo()
        with patch.object(q,"revalidar",return_value=(a["VolumePath"],100)),patch.object(q,"somente_leitura_volume",return_value=None),patch.object(q,"VolumeDireto") as v:
            with self.assertRaises(ValueError):q.verificar_rapido(a,Event(),lambda *_:None)
            v.assert_not_called()
    def test_prevalidacao_revalida_politica_fresca(self):
        a=alvo()
        def fake(_,politica=None):politica(a|{"DiskIsReadOnly":True})
        with patch.object(q,"revalidar",side_effect=fake),patch.object(q,"VolumeDireto") as v:
            with self.assertRaises(ValueError):q.verificar_rapido(a,Event(),lambda *_:None)
            v.assert_not_called()

class Midia:
    def __init__(self,missing=False,alias=False,write_fail=False,restore_fail=False,read_fail=False,flush_fail=False):
        self.bloco=4096;self.length=2*q.MARGEM+16*self.bloco;self.pos=q.amostrar(self.length,self.bloco)
        self.cells={p:bytes([i+1])*self.bloco for i,p in enumerate(self.pos)}
        self.before=copy.deepcopy(self.cells);self.missing=missing;self.alias=alias
        self.write_fail=write_fail;self.restore_fail=restore_fail;self.read_fail=read_fail;self.flush_fail=flush_fail
        self.writes=[];self.flushed=0
    def canon(self,p):return self.pos[0] if self.alias and p==self.pos[-1] else p
    def ler(self,p):
        if self.read_fail and p==self.pos[3] and not self.writes:raise OSError("read failure")
        return self.cells[self.canon(p)]
    def gravar(self,p,b):
        original=(b==self.before[self.canon(p)])
        self.writes.append((p,original))
        if self.restore_fail and original and p==self.pos[4]:raise OSError("restore failure")
        if self.missing and p==self.pos[-1]:return
        self.cells[self.canon(p)]=bytes(b)
        if self.write_fail and not original and p==self.pos[3]:raise OSError("partial write")
    def flush(self):
        self.flushed+=1
        if self.flush_fail and self.flushed==1:raise OSError("cache/flush failure")

class Motor(TestCase):
    def run_case(self,v,event=None,hook=None):
        e=event or Event();log=[]
        def progress(*a):
            log.append(a)
            if hook:hook(e,*a)
        r=q.testar_amostras(v,e,progress,embaralhar=lambda _:None)
        self.assertTrue(all(0<=done<=total for _,done,total,_ in log))
        return r,log
    def test_saudavel_restauracao_integral(self):
        v=Midia();r,log=self.run_case(v)
        self.assertEqual(r["verificados"],len(v.pos));self.assertEqual(r["erros_restauracao"],0);self.assertEqual(v.cells,v.before)
        self.assertEqual(log[-1][1],log[-1][2]);self.assertEqual(v.flushed,2)
    def test_capacidade_inexistente_e_alias(self):
        for kw in ("missing","alias"):
            with self.subTest(kw=kw):
                v=Midia(**{kw:True});r,_=self.run_case(v)
                self.assertLess(r["verificados"],r["amostras"]);self.assertTrue(r["falha"]);self.assertEqual(r["erros_restauracao"],0)
                # No simulador de alias, as duas posições virtuais representam a mesma célula física.
                self.assertEqual(v.cells,v.before)
    def test_escrita_parcial_tambem_restaurada(self):
        v=Midia(write_fail=True);r,_=self.run_case(v)
        self.assertEqual(r["gravados"],3);self.assertEqual(r["verificados"],0);self.assertEqual(r["erros_restauracao"],0)
        self.assertEqual(v.cells,v.before);self.assertIn((v.pos[3],True),v.writes)
    def test_leitura_original_incompleta_nao_escreve(self):
        v=Midia(read_fail=True);r,_=self.run_case(v)
        self.assertEqual(v.writes,[]);self.assertTrue(r["falha"]);self.assertEqual(r["verificados"],0)
    def test_falha_restauracao_nao_pode_ser_aprovada(self):
        v=Midia(restore_fail=True);r,_=self.run_case(v)
        self.assertEqual(r["verificados"],r["amostras"]);self.assertGreater(r["erros_restauracao"],0);self.assertIn(q.RESTAURACAO_FALHOU,r["estados"])
    def test_flush_falho_nao_aprova(self):
        v=Midia(flush_fail=True);r,_=self.run_case(v)
        self.assertEqual(r["verificados"],0);self.assertTrue(r["falha"]);self.assertEqual(v.cells,v.before)
    def test_cancelar_antes_de_escrever(self):
        v=Midia();e=Event();e.set();r,_=self.run_case(v,e)
        self.assertTrue(r["cancelado"]);self.assertEqual(v.writes,[])
    def test_cancelar_durante_gravacao_ou_releitura_restaura(self):
        for fase in ("Gravando amostras","Relendo amostras"):
            with self.subTest(fase=fase):
                v=Midia()
                def hook(e,f,*_):
                    if f==fase:e.set()
                r,_=self.run_case(v,hook=hook)
                self.assertTrue(r["cancelado"]);self.assertEqual(v.cells,v.before);self.assertEqual(r["erros_restauracao"],0)
    def test_desconexao_durante_gravacao_nao_aprova_restauracao(self):
        v=Midia();original=v.gravar
        def unplug(p,b):
            if len(v.writes)>=3:
                raise OSError("dispositivo desconectado")
            original(p,b)
        v.gravar=unplug
        r,_=self.run_case(v)
        self.assertTrue(r["falha"]);self.assertEqual(r["verificados"],0)
        self.assertGreater(r["erros_restauracao"],0)
    def test_ordem_aleatoria_nao_muda_cobertura(self):
        v=Midia();r=q.testar_amostras(v,Event(),lambda *_:None,embaralhar=list.reverse)
        self.assertEqual(r["verificados"],len(v.pos));self.assertEqual(v.cells,v.before)
        self.assertEqual(v.writes[0][0],v.pos[-1])
    def test_ui_falha_nao_interrompe_rollback(self):
        v=Midia()
        def fail(*_):raise RuntimeError("UI")
        r=q.testar_amostras(v,Event(),fail,embaralhar=lambda _:None)
        self.assertEqual(r["erros_restauracao"],0);self.assertEqual(v.cells,v.before)

class Win32Fake:
    def __init__(self,a,lock_ok=True,change=False):
        self.a=a;self.lock_ok=lock_ok;self.change=change;self.locked=False;self.closed=False;self.offset=0
        self.io=[];self.storage={};self.writes=[]
        self.CreateFileW=Mock(return_value=123)
        self.CloseHandle=Mock(side_effect=self.close)
        self.DeviceIoControl=Mock(side_effect=self.ioctl)
        self.SetFilePointerEx=Mock(side_effect=self.seek)
        self.ReadFile=Mock(side_effect=self.read)
        self.WriteFile=Mock(side_effect=self.write)
        self.FlushFileBuffers=Mock(return_value=True)
    def close(self,*_):self.closed=True;return True
    def ioctl(self,h,code,ib,ilen,ob,size,n,*_):
        self.io.append(code);d=descritores(self.a)
        if code==q.LOCK:
            self.locked=self.lock_ok;return self.lock_ok
        if code==q.UNLOCK:self.locked=False;return True
        if code==q.GET_EXTENTS:
            b=d[0]
            if self.change and self.locked:b=struct.pack("<I4xI4xqq",1,0,self.a["Offset"],self.a["Size"])
        elif code==q.GET_NUMBER:b=d[1]
        elif code==q.QUERY_PROPERTY:b=d[2] if struct.unpack_from("<I",ib.raw)[0]==0 else d[3]
        elif code==q.GET_LENGTH:b=d[4]
        else:raise AssertionError(code)
        C.memmove(ob,b,len(b));n._obj.value=len(b);return True
    def seek(self,h,offset,*_):self.offset=offset;return True
    def read(self,h,ptr,size,n,*_):
        C.memmove(ptr,self.storage.get(self.offset,b"\0"*size),size);n._obj.value=size;return True
    def write(self,h,ptr,size,n,*_):
        if not self.locked:raise AssertionError("escrita desbloqueada")
        self.writes.append(self.offset);self.storage[self.offset]=C.string_at(ptr,size);n._obj.value=size;return True

class Adaptador(TestCase):
    def run_fake(self,api,fn):
        with patch.object(q,"confirmar_montagem"),patch.object(q.C,"WinDLL",return_value=api,create=True),patch.object(q.C,"get_last_error",return_value=5,create=True),patch.object(q.C,"WinError",side_effect=lambda _:OSError("Win32"),create=True):
            fn()
    def test_handle_de_volume_exclusivo_e_offsets_admitidos(self):
        a=alvo();api=Win32Fake(a)
        def run():
            with q.VolumeDireto(a) as v:
                off=q.amostrar(v.length,v.bloco)[0];v.gravar(off,b"X"*v.bloco);self.assertEqual(v.ler(off),b"X"*v.bloco)
                with self.assertRaises(ValueError):v.gravar(0,b"X"*v.bloco)
                with self.assertRaises(ValueError):v.gravar(v.length,b"X"*v.bloco)
            with self.assertRaises(ValueError):v.gravar(off,b"X"*4096)
        self.run_fake(api,run)
        self.assertEqual(api.CreateFileW.call_args.args[0],a["VolumePath"][:-1]);self.assertEqual(len(api.writes),1);self.assertTrue(api.closed)
        self.assertEqual(api.io.count(q.LOCK),1);self.assertEqual(api.io.count(q.UNLOCK),1)
    def test_lock_falho_fecha_sem_escrever(self):
        a=alvo();api=Win32Fake(a,lock_ok=False)
        def run():
            with self.assertRaises(OSError):
                with q.VolumeDireto(a):self.fail("lock falhou")
        self.run_fake(api,run);self.assertTrue(api.closed);self.assertFalse(api.writes);self.assertNotIn(q.UNLOCK,api.io)
    def test_troca_de_disco_apos_lock_fecha_sem_escrever(self):
        a=alvo();api=Win32Fake(a,change=True)
        def run():
            with self.assertRaises(ValueError):
                with q.VolumeDireto(a):self.fail("identidade alterada")
        self.run_fake(api,run);self.assertTrue(api.closed);self.assertFalse(api.writes);self.assertIn(q.UNLOCK,api.io)
    def test_disco_interno_nem_abre_handle(self):
        a=alvo(BusType="NVMe");api=Win32Fake(a)
        def run():
            with self.assertRaises(ValueError):
                with q.VolumeDireto(a):self.fail("interno")
        self.run_fake(api,run);api.CreateFileW.assert_not_called()

class NativoWindows(TestCase):
    @skipUnless(os.name=="nt","Consulta nativa apenas no Windows")
    def test_sistema_continua_inacessivel_para_motor_rapido(self):
        from consultas_windows import mapa_discos
        vivos=mapa_discos()
        # O inventário real pode ser consultado, mas nunca é aberto pelo motor rápido.
        self.assertTrue(any(d.get("IsBoot") is True or d.get("IsSystem") is True for d in vivos))
        for p in cap.candidatos(vivos):
            self.assertNotEqual(p.get("DriveLetter"),os.environ.get("SystemDrive","C:")[0].upper())

if __name__=="__main__":main(verbosity=2)
