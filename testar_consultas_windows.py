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

if __name__=="__main__":unittest.main()
