"""Regressões Qt das consultas integradas, com dados simulados e sem comandos administrativos."""
import os
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","windows" if os.name=="nt" else "offscreen")
# Asserções e capturas em português não dependem do idioma da VM.
import idioma
idioma.IDIOMA="pt"
from PySide6.QtWidgets import QApplication,QLabel
from central import Window
from tema import aplicar_tema
from integradas import TelaIntegrada,LISTAS_DETALHES
from consulta_componentes import protecao,idade_dias
from consultas_windows import CONSULTAS
from paineis_consulta import TelaConsultaVisual
from limpeza import EscolherLimpeza

assert protecao(None)[0]=="Não informado" and protecao("False")[0]=="Não informado"
assert protecao(False)[0]=="Desativada" and protecao(True)[0]=="Ativada"
assert idade_dias(4294967295)==idade_dias(None)=="Não informado" and idade_dias(0)=="Hoje"
app=QApplication([]);app.setStyle("Fusion");w=Window(False)
dest=Path(os.environ.get("WINOPTIMUS_CAPTURAS_CONSULTAS","capturas-consultas"));dest.mkdir(parents=True,exist_ok=True)

def consulta(nome,modo,dados):
    d=TelaIntegrada(w,nome);d.first=False;d.modo=modo;d.concluido(dados);return d

def receber(d,modo,dados):
    d.modo=modo;d.concluido(dados)

def textos(p):
    app.processEvents()
    return " ".join(x.text() for x in p.findChildren(QLabel))

def captura(d,nome,tamanho=(920,550)):
    d.resize(*tamanho);d.show();app.processEvents()
    assert d.grab().save(str(dest/(nome+".png")))
    d.hide()

s=consulta("Segurança","consulta",[dict(AntivirusEnabled=True,RealTimeProtectionEnabled=False,
    AntivirusSignatureVersion="1.450.209.0",AntivirusSignatureAge=0,QuickScanAge=3,FullScanAge=4294967295)])
assert all(x in textos(s.cards_widget) for x in ("Ativada","Desativada","Não informado","Hoje"))
with patch.object(s,"executar") as executar,patch("integradas.confirmar",return_value=False) as confirmar:
    s.acoes[0].click();confirmar.assert_called_once();executar.assert_not_called()
    w.busy=True;s.defender("Verificação rápida","Start-MpScan -ScanType QuickScan")
    assert confirmar.call_count==1;w.busy=False
receber(s,"Firewall",[{"Name":"Private","Enabled":True}])
receber(s,"Ameaças",[])
s.tabs.setCurrentIndex(1);assert s.seguranca_tables["Firewall"].rowCount()==1 and "1 registro" in s.status.text()
s.tabs.setCurrentIndex(2);assert "0 registro" in s.status.text()
receber(s,"Ameaças",RuntimeError("sem acesso"));assert "indisponível" in s.status.text()
s.tabs.setCurrentIndex(0);assert "1 registro" in s.status.text()

rotas=consulta("Rotas de rede","consulta",[
    {"DestinationPrefix":"0.0.0.0/0","NextHop":"192.168.1.1","InterfaceAlias":"Ethernet","RouteMetric":25,"AddressFamily":2},
    {"DestinationPrefix":"::/0","NextHop":"fe80::1","InterfaceAlias":"Ethernet","RouteMetric":30,"AddressFamily":23}])
assert [v.text() for v in rotas.resumos["rotas"]]==["1","1"]
rotas.familia.setCurrentIndex(2);assert rotas.table.isRowHidden(0) and not rotas.table.isRowHidden(1)
rotas.familia.setCurrentIndex(0);rotas.busca.setText("192.168");assert not rotas.table.isRowHidden(0) and rotas.table.isRowHidden(1)
rotas.busca.clear()
with patch.object(rotas,"executar") as executar:
    rotas.tabs.setCurrentIndex(1);executar.assert_not_called()
    rotas.tracebutton.click();assert executar.call_args.args[1]=="trace"
receber(rotas,"trace",[[1,"1 ms","1 ms","*","192.168.1.1"]]);assert rotas.traces.rowCount()==1
rotas.tabs.setCurrentIndex(0)

estat=consulta("Estatísticas","consulta",[
    dict(Name=n,ReceivedBytes=1073741824,SentBytes=524288000,ReceivedUnicastPackets=220001,SentUnicastPackets=132001,ReceivedPacketErrors=0,OutboundPacketErrors=0)
    for n in ("Ethernet","Wi-Fi")])
assert "Ethernet" in textos(estat.cards_widget) and "Wi-Fi" in textos(estat.cards_widget)
estat.busca.setText("Ethernet");app.sendPostedEvents(None,0);app.processEvents()
assert "Ethernet" in textos(estat.cards_widget)
estat.busca.clear()

listas={}
for nome,visiveis in LISTAS_DETALHES.items():
    campos=CONSULTAS[nome][1]
    dados=[{k:("Registro de exemplo" if i==0 else "valor "+str(i)) for i,k in enumerate(campos)},
           {k:("Outro registro" if i==0 else "campo "+str(i)) for i,k in enumerate(campos)}]
    d=consulta(nome,"consulta",dados);listas[nome]=d
    assert [v.text() for v in d.resumos["consulta"]]==["2","2"]
    d.table.selectRow(0)
    assert "Registro de exemplo" in d.detalhe.toPlainText()
    assert all(d.table.isColumnHidden(i)==(i not in visiveis) for i in range(len(campos)))
    d.busca.setText("Outro");assert d.table.isRowHidden(0) and d.resumos["consulta"][1].text()=="1"
    assert not d.detalhe.toPlainText()
    d.busca.clear();d.table.selectRow(0)
# Exportação preserva campos ocultos e escapa fórmulas.
d=listas["Eventos"];d.dados[0]["Message"]="=1+1";receber(d,"consulta",d.dados)
with TemporaryDirectory() as tmp:
    path=str(Path(tmp)/"eventos.csv")
    with patch("integradas.QFileDialog.getSaveFileName",return_value=(path,"")):d.exportar()
    with open(path,encoding="utf-8-sig") as f:linhas=list(csv.reader(f,delimiter=";"))
    assert len(linhas[0])==5 and linhas[1][-1]=="'=1+1"
d.table.selectRow(0)

wu=consulta("Windows Update","historico",[
    {"Title":"Atualização de segurança","Date":"2026-12-22","Result":3,"Operation":1}])
assert wu.table.item(0,2).text()=="Concluído com erros"
with patch.object(wu,"executar") as executar:
    wu.tabs.setCurrentIndex(1);executar.assert_not_called()
    wu.update_button.click();assert executar.call_args.args[1]=="updates"
receber(wu,"updates",[{"Title":"Atualização cumulativa","KB":"KB123456","Downloaded":False,"Size":1000000,"Reboot":True}])
assert wu.update_table.rowCount()==1

som=TelaConsultaVisual(w,"Som");som.first=False
som.receber([{"Name":"NVIDIA High Definition Audio","Manufacturer":"NVIDIA","Status":"OK"},
             {"Name":"USB Headset","Manufacturer":"USB Audio","Status":"Unknown"}])
assert [v.text() for v in som.contadores]==["2","1"]
assert "não indica necessariamente" in som.sumario.text()
with patch("paineis_consulta.launch") as launch:
    w.busy=True;som.abrir("ms-settings:sound");launch.assert_not_called();w.busy=False
    som.abrir("ms-settings:sound");launch.assert_called_once()
som.receber(som.dados)
adapt=TelaConsultaVisual(w,"Adaptadores de rede");adapt.first=False
adapt.receber([{"Name":"Ethernet","Status":"Up","LinkSpeed":"1 Gbps","MacAddress":"00-11-22-33-44-55"},
               {"Name":"Wi-Fi","Status":"Disconnected","LinkSpeed":"0 bps"}])
assert [v.text() for v in adapt.contadores]==["2","1"]
limp=EscolherLimpeza(w);assert not limp.extras() and all(not g.startswith("Prefetch") for g in limp.grupos())
assert limp.analisar_btn.isEnabled()
for c in limp.checks.values():c.setChecked(False)
assert not limp.analisar_btn.isEnabled() and limp.count.text().startswith("0 de ")
for g,c in limp.checks.items():c.setChecked(not g.startswith("Prefetch"))
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for nome,dlg in (("seguranca",s),("rotas",rotas),("estatisticas",estat),
        ("eventos",d),("som",som),("adaptadores",adapt),("limpeza",limp),("windows-update",wu)):
        captura(dlg,nome+"-"+tema,(850,545) if tema=="claro" else (960,560))
# Falhas não mantêm registros antigos disponíveis.
receber(s,"consulta",RuntimeError("indisponível"));assert "indisponível" in textos(s.cards_widget)
receber(rotas,"consulta",RuntimeError("falha"));assert rotas.table.rowCount()==0 and all(v.text()=="—" for v in rotas.resumos["rotas"])
receber(d,"consulta",RuntimeError("falha"));assert d.table.rowCount()==0 and not d.detalhe.toPlainText()
receber(wu,"updates",RuntimeError("falha"));assert wu.update_table.rowCount()==0
som.receber(RuntimeError("falha"));assert all(v.text()=="—" for v in som.contadores)
print("Consultas: widgets reais, filtros, estados, exportação, proteção e capturas nos dois temas aprovados.")
