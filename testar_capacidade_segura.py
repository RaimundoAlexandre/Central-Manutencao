"""Regressões puras: nenhuma escrita em dispositivos; API e inventário simulados."""
import copy
import ctypes as C
import os
import tempfile
from pathlib import Path
from threading import Event
from unittest import TestCase, main, skipUnless
from unittest.mock import patch
import capacidade_disco as cap
import consultas_windows as consultas

CAMINHO=r"E:\WinOptimusTeste.vhdx"

def disco(n,letra,bus="USB",**kw):
    p=dict(DiskNumber=n,PartitionNumber=1,UniqueId=f"part-{n}",Offset=2**20,Size=2**30,
           DriveLetter=letra,IsBoot=False,IsSystem=False,IsHidden=None,IsReadOnly=None,IsOffline=False,
           MbrType=7,OperationalStatus="Online",VolumeReadOnly=False,
           VolumePath="\\\\?\\Volume{12345678-1234-1234-1234-"+f"{n:012x}"+"}\\",
           FileSystem="NTFS",SizeRemaining=900*2**20)
    return dict(Number=n,Size=2**31,Name=f"Disco {n}",BusType=bus,Path=f"path-{n}",UniqueId=f"disk-{n}",
                PartitionStyle="MBR",BootFromDisk=False,IsClustered=False,IsBoot=False,IsSystem=False,
                IsReadOnly=False,IsOffline=False,Partitions=[p]) | kw

class Seguranca(TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"WINOPTIMUS_TEST_VHD":CAMINHO})
        self.env.start();self.addCleanup(self.env.stop)
        self.usb=disco(1,"E");self.vhd=disco(2,"D","File Backed Virtual")
        self.interno=disco(0,"C","NVMe",IsBoot=True,IsSystem=True)
        self.prova=dict(ImagePath=CAMINHO,Number=2,Path="path-2",UniqueId="disk-2")

    def marcar(self,ds,prova=None):
        with patch.object(cap,"read_json",return_value=self.prova if prova is None else prova):
            cap.marcar_vhd_teste(ds)
        return cap.candidatos(ds)

    def test_mbr_nulls_confirmados_por_volume(self):
        self.assertEqual(len(cap.candidatos([self.usb])),1)

    def test_mbr_nao_confunde_null_com_false(self):
        for updates in (dict(VolumeReadOnly=None),dict(VolumeReadOnly=True),dict(MbrType=23),
                        dict(MbrType=None),dict(OperationalStatus="Offline"),dict(IsHidden=True),
                        dict(IsReadOnly=True),dict(IsBoot=None),dict(IsSystem=None),dict(IsOffline=None)):
            with self.subTest(updates=updates):
                d=copy.deepcopy(self.usb);d["Partitions"][0].update(updates)
                self.assertFalse(cap.candidatos([d]))

    def test_api_nativa_flags_e_falha(self):
        from unittest.mock import Mock
        for retorno,flags,esperado in ((True,0,False),(True,0x80000,True),(False,0,None)):
            fn=Mock(side_effect=lambda *a: (setattr(a[5]._obj,"value",flags),retorno)[1])
            with patch.object(cap.C,"WinDLL",create=True,return_value=Mock(GetVolumeInformationW=fn)):
                self.assertIs(cap.somente_leitura_volume(self.usb["Partitions"][0]["VolumePath"]),esperado)

    def test_imagem_exclusiva_e_arquivo_adicional_bloqueado(self):
        with tempfile.TemporaryDirectory() as pasta:
            imagem=Path(pasta)/"WinOptimusTeste.vhdx";imagem.touch()
            cap.conferir_pasta_vazia(pasta,imagem.name)
            (Path(pasta)/"dados.txt").touch()
            with self.assertRaises(ValueError):cap.conferir_pasta_vazia(pasta,imagem.name)
            (Path(pasta)/"dados.txt").unlink();imagem.unlink()
            with self.assertRaises(ValueError):cap.conferir_pasta_vazia(pasta,imagem.name)

    def test_gpt_null_continua_bloqueado(self):
        self.usb["PartitionStyle"]="GPT"
        self.assertFalse(cap.candidatos([self.usb]))

    def test_normalizacao_consulta_api_sem_gravar(self):
        self.usb["Partitions"][0].pop("VolumeReadOnly")
        with patch.object(consultas,"read_json",return_value=[self.usb,self.interno]),patch.object(cap,"somente_leitura_volume",return_value=False) as fn:
            with patch.dict(os.environ,{"WINOPTIMUS_TEST_VHD":""}):
                r=consultas.mapa_discos()
        self.assertEqual(len(cap.candidatos(r)),1);fn.assert_called_once_with(self.usb["Partitions"][0]["VolumePath"])

    def test_recuperacao_tem_consulta_mbr_isolada_da_capacidade(self):
        with patch.object(consultas,"read_json",return_value=[self.usb,self.interno]),patch.object(cap,"somente_leitura_volume",return_value=False) as fn:
            with patch.dict(os.environ,{"WINOPTIMUS_TEST_VHD":""}):
                r=consultas.mapa_discos(para_recuperacao=True)
        self.assertEqual(fn.call_count,2)
        self.assertEqual(len(cap.candidatos(r)),1)
        self.assertEqual(cap.candidatos(r)[0]["DriveLetter"],"E")

    def test_c_ate_usb_protegido(self):
        for bus in ("USB","SATA","NVMe","RAID","Storage Spaces"):
            self.assertFalse(cap.candidatos([disco(0,"C",bus)]))

    def test_disks_internos_fora_de_c_protegidos(self):
        for bus in ("SATA","NVMe","RAID","Storage Spaces","Virtual","Unknown"):
            self.assertFalse(cap.candidatos([disco(3,"F",bus)]))

    def test_flags_criticas_nunca_sao_relaxadas(self):
        for k in ("IsBoot","IsSystem","IsOffline","IsReadOnly"):
            for v in (None,True):
                with self.subTest(k=k,v=v):self.assertFalse(cap.candidatos([disco(1,"E",**{k:v})]))

    def test_vhd_bloqueado_por_padrao(self):
        with patch.dict(os.environ,{"WINOPTIMUS_TEST_VHD":""}):
            r=self.marcar([self.usb,self.vhd,self.interno])
        self.assertEqual([p["DriveLetter"] for p in r],["E"])

    def test_autoriza_apenas_imagem_confirmada(self):
        outro=disco(3,"F","File Backed Virtual")
        r=self.marcar([self.usb,self.vhd,self.interno,outro])
        self.assertEqual([p["DriveLetter"] for p in r],["E","D"])
        self.assertEqual(r[1]["VhdTeste"]["HostNumber"],1)

    def test_vhd_sem_prova_ou_mapeamento_divergente(self):
        for updates in (dict(ImagePath=r"C:\WinOptimusTeste.vhdx"),dict(Number=3),dict(Path="errado"),dict(UniqueId="outro")):
            r=self.marcar([self.usb,self.vhd],self.prova|updates)
            self.assertEqual([p["DriveLetter"] for p in r],["E"])

    def test_erro_de_consulta_vhd_falha_fechada(self):
        with patch.object(cap,"read_json",side_effect=RuntimeError("falha")):
            cap.marcar_vhd_teste([self.usb,self.vhd])
        self.assertEqual([p["DriveLetter"] for p in cap.candidatos([self.usb,self.vhd])],["E"])

    def test_vhd_anfitriao_interno_ou_critico(self):
        for updates in (dict(BusType="NVMe"),dict(IsSystem=True),dict(BootFromDisk=True),dict(IsClustered=True)):
            h=self.usb|updates
            self.assertFalse(any(p.get("VhdTeste") for p in self.marcar([h,self.vhd])))

    def test_vhd_critico_protegido_mesmo_montado(self):
        for updates in (dict(IsBoot=True),dict(IsReadOnly=True),dict(IsOffline=None),dict(BootFromDisk=True),dict(IsClustered=True)):
            v=self.vhd|updates
            self.assertFalse(any(p.get("VhdTeste") for p in self.marcar([self.usb,v])))

    def test_caminho_invalido_nao_authoriza(self):
        for path in ("1",r"C:\WinOptimusTeste.vhdx",r"E:\sub\WinOptimusTeste.vhdx",r"E:\outro.vhdx"):
            with patch.dict(os.environ,{"WINOPTIMUS_TEST_VHD":path}):
                self.assertFalse(any(p.get("VhdTeste") for p in self.marcar([self.usb,self.vhd])))

    def test_troca_de_anfitriao_invalida_identidade(self):
        a=self.marcar([self.usb,self.vhd])[1]
        h=self.usb|dict(UniqueId="novo")
        b=self.marcar([h,self.vhd])[1]
        self.assertNotEqual(cap.identidade(a),cap.identidade(b))

    def test_preflight_valida_usb_e_volume_sem_escrever(self):
        a=self.marcar([self.usb,self.vhd])[1]
        with patch.object(consultas,"mapa_discos",return_value=[self.usb,self.vhd]),patch.object(cap,"read_json",return_value=[]),patch.object(cap,"confirmar_montagem") as m,patch.object(cap,"conferir_pasta_vazia") as v,patch.object(cap.shutil,"disk_usage") as uso:
            uso.return_value.free=2*cap.BLOCO
            raiz,_=cap.revalidar(a)
            self.assertEqual(raiz,a["VolumePath"]);self.assertEqual(m.call_count,2)
            self.assertEqual(v.call_args_list[-1].args,(a["VhdTeste"]["HostVolume"],"WinOptimusTeste.vhdx"))

    def test_preflight_rejeita_pagefile_no_usb(self):
        a=self.marcar([self.usb,self.vhd])[1]
        with patch.object(consultas,"mapa_discos",return_value=[self.usb,self.vhd]),patch.object(cap,"read_json",return_value=[{"Name":r"E:\pagefile.sys"}]),patch.object(cap,"confirmar_montagem") as m:
            with self.assertRaises(ValueError):cap.revalidar(a)
            m.assert_not_called()

class NativoWindows(TestCase):
    @skipUnless(os.name=="nt","API de volume somente no Windows")
    def test_consulta_real_sem_escrever_no_volume_do_sistema(self):
        from ctypes import wintypes as W
        api=C.WinDLL("kernel32",use_last_error=True)
        fn=api.GetVolumeNameForVolumeMountPointW
        fn.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD];fn.restype=W.BOOL
        raiz=os.environ.get("SystemDrive","C:")+"\\"
        buf=C.create_unicode_buffer(128)
        self.assertTrue(fn(raiz,buf,len(buf)),C.get_last_error())
        self.assertTrue(cap.volume_guid(buf.value))
        self.assertIs(cap.somente_leitura_volume(buf.value),False)
        cap.confirmar_montagem(raiz[0],buf.value)

class ArquivoSimulado:
    def __init__(self,limite=999,sobrepor=False):
        self.blocos=[];self.limite=limite;self.sobrepor=sobrepor;self.fechado=False;self.i=0
    def __enter__(self):return self
    def __exit__(self,*_):self.fechado=True
    def preparar_leitura(self):self.i=0
    def transferir(self,buf,gravar):
        if gravar:
            if len(self.blocos)>=self.limite:raise OSError("Sem espaço no anfitrião")
            b=C.string_at(buf,cap.BLOCO);self.blocos.append(b)
            if self.sobrepor:self.blocos=[b]*len(self.blocos)
        else:
            C.memmove(buf,self.blocos[self.i],cap.BLOCO);self.i+=1

class Motor(TestCase):
    def test_integridade_erro_de_gravacao_e_sobreposicao(self):
        for arq,g,v,e in ((ArquivoSimulado(),4,4,None),(ArquivoSimulado(2),2,0,2),(ArquivoSimulado(sobrepor=True),4,0,0)):
            with self.subTest(g=g,v=v,e=e):
                r=cap.testar_blocos("simulado",cap.RESERVA+4*cap.BLOCO,Event(),lambda *_:None,lambda _:arq)
                self.assertEqual((r["gravados"],r["verificados"],r["erro"]),(g,v,e))
                self.assertTrue(arq.fechado)

    def test_cancelamento_sem_escrita(self):
        cancelar=Event();cancelar.set()
        r=cap.testar_blocos("simulado",cap.RESERVA+cap.BLOCO,cancelar,lambda *_:None,lambda _:self.fail("Abriu arquivo"))
        self.assertTrue(r["cancelado"]);self.assertEqual(r["gravados"],0)

if __name__=="__main__":main(verbosity=2)
