"""Regressões de consultas integradas, sem executar comandos reais do Windows."""
import unittest
from unittest.mock import patch
import consultas_windows as c

class Consultas(unittest.TestCase):
    def test_desbloqueio_revalida_identidade_e_nao_forca(self):
        import arquivos_bloqueados as b
        alvo=b.Bloqueio("Editor",54321,"",1234,1,1)
        reutilizado=b.Bloqueio("Outro",54321,"",5678,1,1)
        servico=b.Bloqueio("Serviço",54322,"Spooler",1235,3,0)
        with patch.object(b,"identificar",return_value=([reutilizado],0)),patch.object(b,"fechar_aplicativo") as fechar:
            self.assertIn("não está mais associado",b.desbloquear("arquivo",alvo)[2])
            fechar.assert_not_called()
        with patch.object(b,"fechar_aplicativo") as fechar:
            with self.assertRaises(ValueError):b.desbloquear("arquivo",servico)
            fechar.assert_not_called()
        with patch.object(b,"identificar",side_effect=[([alvo],0),([],0)]),patch.object(b,"fechar_aplicativo") as fechar,patch.object(b.time,"sleep"):
            self.assertIn("Nenhum processo",b.desbloquear("arquivo",alvo)[2])
            fechar.assert_called_once_with(alvo)
        with patch.object(b,"identificar",return_value=([alvo],0)),patch.object(b,"fechar_aplicativo") as fechar,patch.object(b.time,"sleep"):
            self.assertIn("ainda utiliza",b.desbloquear("arquivo",alvo)[2])
            fechar.assert_called_once_with(alvo)
        with patch.object(b,"identificar",side_effect=[([alvo],0),([servico],0)]),patch.object(b,"fechar_aplicativo"),patch.object(b.time,"sleep"):
            self.assertIn("outros processos",b.desbloquear("arquivo",alvo)[2])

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

    def test_volumes_locais(self):
        """Inventário preservado sem disponibilizar ações de escrita."""
        with patch.object(c,"read_json",return_value=[{"DriveLetter":"D"}]) as rd:
            self.assertEqual(c.volumes_locais(),[{"DriveLetter":"D"}])
            self.assertIn("Get-Volume",rd.call_args.args[0])
            self.assertNotIn("Optimize-Volume",rd.call_args.args[0])
        for nome in ("Gerenciar discos","Otimizar discos"):
            self.assertNotIn(nome,c.CONSULTAS)
            self.assertNotIn(nome,c.FALLBACK)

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

class Eventos(unittest.TestCase):
    """Testes sem chamadas administrativas reais: alvo, revalidação e resultado."""
    def test_servico_isolado(self):
        import eventos_diagnostico as e
        evento={"ProviderName":"Service Control Manager","Id":7031,"ServiceTarget":"Áudio do Windows"}
        parado={"Name":"Audiosrv","DisplayName":"Áudio do Windows","State":"Stopped","StartMode":"Auto"}
        ativo=dict(parado,State="Running")
        with patch.object(e,"consultar",return_value=[parado]) as consultar,patch.object(e,"ps") as ps:
            self.assertEqual(e.verificar_evento(evento)[2],"Audiosrv")
            consultar.assert_called_once_with("Serviços");ps.assert_not_called()
        with patch.object(e,"consultar",side_effect=[[parado],[ativo]]),patch.object(e,"ps",return_value="Iniciado") as ps:
            self.assertEqual(e.corrigir_evento(evento,"Audiosrv")[0],"Corrigido")
            cmd=ps.call_args.args[0]
            self.assertIn("$nome='Audiosrv'",cmd);self.assertNotIn("Set-Service",cmd)
        with patch.object(e,"consultar",return_value=[ativo]),patch.object(e,"ps") as ps:
            self.assertEqual(e.corrigir_evento(evento,"Audiosrv")[0],"Sem alteração");ps.assert_not_called()
        for serv in (dict(parado,StartMode="Disabled"),dict(parado,Name="terceiro"),dict(parado,StartMode="Manual")):
            with patch.object(e,"consultar",return_value=[serv]),patch.object(e,"ps") as ps:
                self.assertIsNone(e.verificar_evento(evento)[2]);ps.assert_not_called()
        with patch.object(e,"consultar",return_value=[parado]),patch.object(e,"ps",return_value="Dependencias"):
            self.assertEqual(e.corrigir_evento(evento,"Audiosrv")[0],"Não corrigido")
        with patch.object(e,"consultar",return_value=[parado]),patch.object(e,"ps",return_value="Iniciado"):
            self.assertEqual(e.corrigir_evento(evento,"Audiosrv")[0],"Não confirmado")
        with patch.object(e,"consultar") as consultar,patch.object(e,"ps") as ps:
            self.assertEqual(e.verificar_evento(dict(evento,ProviderName="outro"))[0],"Revisão manual")
            self.assertIsNone(e.verificar_evento(dict(evento,ServiceTarget=None))[2])
            consultar.assert_not_called();ps.assert_not_called()

class ApresentacaoEventos(unittest.TestCase):
    def test_classificar_e_agrupar_sem_inventar_falhas(self):
        from apresentacao_eventos import resumos_registros
        sucesso={"SourceName":"Microsoft-Windows-WindowsUpdateClient","EventIdentifier":19,"ProductName":"KB123","Message":"Instalado"}
        falha=dict(sucesso,EventIdentifier=20,Message="Erro")
        textos=resumos_registros([sucesso,dict(sucesso,SourceName="Outro"),falha,falha,dict(falha,ProductName="KB999")])
        self.assertIn("Sucesso",textos[0]);self.assertNotIn("Sucesso",textos[1])
        self.assertIn("2 registros semelhantes",textos[2]);self.assertNotIn("semelhantes",textos[4])

if __name__=="__main__":unittest.main()
