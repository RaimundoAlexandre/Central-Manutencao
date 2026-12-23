"""Regressões de consultas integradas, sem executar comandos reais do Windows."""
import unittest
from unittest.mock import patch
import consultas_windows as c

class Consultas(unittest.TestCase):
    def test_rejeita_host_invalido(self):
        with patch.object(c,"run") as run:
            for host in ("", "-d", "a; whoami", "a b"):
                with self.assertRaises(ValueError):c.rastrear(host)
            run.assert_not_called()

    def test_rastreamento(self):
        with patch.object(c,"run",return_value="  1    <1 ms    2 ms     *    192.168.0.1\n  2     *     *     *     Esgotado o tempo limite.") as run:
            rows=c.rastrear("example.com")
            self.assertEqual(rows[0],("1","<1 ms","2 ms","*","192.168.0.1"))
            self.assertEqual(run.call_args.args[0][-1],"example.com")

    def test_otimizacao_revalida_volume(self):
        with patch.object(c,"ps",return_value="OK") as ps:
            for letra,ident in (("A;","id"),("C",""),("C","id\n")):
                with self.assertRaises(ValueError):c.otimizar(letra,ident,False)
            ps.assert_not_called()
            c.otimizar("D","id'original",True)
            cmd=ps.call_args.args[0]
            self.assertIn("UniqueId -cne 'id''original'",cmd)
            self.assertIn("-Analyze",cmd)
            self.assertNotIn("-Defrag",cmd)
            c.otimizar("D","id",False)
            self.assertNotIn("-Defrag",ps.call_args.args[0])

    def test_consulta_e_formatacao(self):
        with patch.object(c,"read_json",return_value={"Name":"inválido"}):
            with self.assertRaises(RuntimeError):c.consultar("Estatísticas")
        with patch.object(c,"read_json",return_value=[{"Name":"Ethernet"}]) as p:
            self.assertEqual(c.consultar("Estatísticas"),[{"Name":"Ethernet"}])
            self.assertIn("Get-NetAdapterStatistics",p.call_args.args[0])
        self.assertEqual(c.formatar("ReceivedBytes",1024),"1.00 KiB")
        self.assertEqual(c.formatar("Enabled",False),"Não")

    def test_mapa_preserva_geometria(self):
        """Não confunde intervalos sem partição com espaço livre no sistema de arquivos."""
        p={"Offset":10,"Size":60,"PartitionNumber":1}
        d={"Size":100,"Partitions":[p]}
        self.assertEqual(c.segmentos_disco(d),[(0,10,None),(10,60,p),(70,30,None)])
        self.assertEqual(c.segmentos_disco({"Size":100,"Partitions":[]}),[(0,100,None)])
        with patch.object(c,"read_json",return_value=[d]) as read:
            self.assertEqual(c.mapa_discos(),[d])
            self.assertIn("Get-Disk",read.call_args.args[0])

    def test_mapa_geometria_invalida(self):
        """Não desenha proporções falsas quando a geometria não é coerente."""
        for partes in ([{"Offset":-1,"Size":10}], [{"Offset":95,"Size":10}],
            [{"Offset":1,"Size":50},{"Offset":25,"Size":40}], [{"Offset":"1","Size":10}]):
            with self.assertRaises(ValueError):
                c.segmentos_disco({"Size":100,"Partitions":partes})

    def test_alteracoes_disponiveis_apenas_vhd(self):
        """Nenhum comando de partição pode ser emitido para disco físico/protegido."""
        import disco_operacoes as disco
        alvo={"DiskNumber":9,"PartitionNumber":1,"Size":1073741824,"Offset":1048576,
            "DriveLetter":"V","Guid":"{a1234567-1234-1234-1234-123456789abc}",
            "UniqueId":"p'", "DiskUniqueId":"d'", "BusType":"File Backed Virtual","IsBoot":False,"IsSystem":False}
        with patch.object(disco,"ps",return_value="OK") as ps:
            for alterado in ({**alvo,"BusType":"SATA"},{**alvo,"IsBoot":True},{**alvo,"Guid":"x;whoami"},{**alvo,"DiskUniqueId":""}):
                with self.assertRaises(ValueError):disco.executar(alterado,"excluir")
            ps.assert_not_called()
            disco.executar(alvo,"redimensionar",536870912)
            script=ps.call_args.args[0]
            self.assertIn("Get-PartitionSupportedSize",script)
            self.assertIn("Resize-Partition -InputObject $p",script)
            self.assertIn("UniqueId -cne 'd''",script)
            disco.executar(alvo,"formatar")
            self.assertIn("Format-Volume -Partition $p",ps.call_args.args[0])
            disco.executar(alvo,"excluir")
            self.assertIn("Remove-Partition -InputObject $p",ps.call_args.args[0])

    def test_directx_origem(self):
        """Bloqueia domínios parecidos, portas alternativas e credenciais na URL."""
        import directx
        self.assertTrue(directx.oficial(directx.URL))
        for url in ("http://download.microsoft.com/a","https://download.microsoft.com.evil/a",
                    "https://download.microsoft.com:8080/a","https://x@download.microsoft.com/a"):
            self.assertFalse(directx.oficial(url))

    def test_directx_resultado(self):
        from directx import verificar_resultado
        todos={"D3DX9":True,"D3DX11":True};faltando={"D3DX9":True,"D3DX11":False}
        self.assertEqual(verificar_resultado(0,todos,todos)[0],"Concluído")
        self.assertEqual(verificar_resultado(0,faltando,faltando)[0],"Parcial")
        self.assertEqual(verificar_resultado(-1442840576,todos,todos)[0],"Não confirmado")
        self.assertEqual(verificar_resultado(1602,todos,todos)[0],"Cancelado")
        self.assertEqual(verificar_resultado(3010,todos,todos)[0],"Reinicialização necessária")

    def test_rede_interfaces(self):
        from consultas_windows import informacoes_rede
        with patch("consultas_windows.read_json",return_value=[{"InterfaceIndex":3,"Dhcp":"Enabled","IPv4":"192.168.1.2","PrefixLength":24}]):
            row=informacoes_rede()[0]
            self.assertEqual(row["IPv4"],["192.168.1.2"])
            self.assertEqual(row["PrefixLength"],[24])
            self.assertEqual(row["Dhcp"],"Automática (DHCP)")

    def test_energia_altera_apenas_selecao(self):
        import energia
        guid="12345678-1234-1234-1234-123456789abc"
        with patch.object(energia,"run",side_effect=[guid+" (Teste) *","","outro"]) as run:
            self.assertEqual(energia.aplicar(guid,{2:600},False)[0],"Executado")
            args=run.call_args_list[1].args[0]
            self.assertEqual(args[1:],["/setacvalueindex",guid,"SUB_SLEEP","STANDBYIDLE","600"])
        with patch.object(energia,"run") as run:
            with self.assertRaises(ValueError):energia.aplicar("x;whoami",{0:600},True)
            run.assert_not_called()

if __name__=="__main__":unittest.main()
