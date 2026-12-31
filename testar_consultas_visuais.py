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
from PySide6.QtWidgets import QApplication,QLabel,QHeaderView
from PySide6.QtCore import Qt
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
    if isinstance(d,TelaIntegrada) and d.nome in LISTAS_DETALHES:
        principal=5 if d.nome in ("Eventos","Confiabilidade") else 0
        h=d.table.horizontalHeader()
        assert h.sectionResizeMode(principal)==QHeaderView.Stretch and not h.stretchLastSection()
        assert d.table.horizontalScrollBarPolicy()!=Qt.ScrollBarAlwaysOff
    assert d.grab().save(str(dest/(nome+".png")))
    d.hide()

# Desbloqueio selecionado exige caminho atual e confirmação; não encerra processos no teste.
from arquivos_bloqueados import TelaBloqueios,Bloqueio
bloqueios=TelaBloqueios(w)
bloqueios.consultado="C:/teste/arquivo.txt";bloqueios.path.setText(bloqueios.consultado)
editor=Bloqueio("Editor de texto",54321,"",1234,1,1)
servico=Bloqueio("Serviço",54322,"Spooler",1235,3,0)
bloqueios.resultado(([editor,servico],0))
assert not bloqueios.unlock.isEnabled()
bloqueios.table.selectRow(0);assert bloqueios.unlock.isEnabled()
with patch("arquivos_bloqueados.confirmar",return_value=False),patch.object(bloqueios,"iniciar") as iniciar:
    bloqueios.unlock.click();iniciar.assert_not_called()
with patch("arquivos_bloqueados.confirmar",return_value=True),patch.object(bloqueios,"iniciar") as iniciar:
    bloqueios.unlock.click();iniciar.assert_called_once()
bloqueios.table.selectRow(1);assert not bloqueios.unlock.isEnabled()
bloqueios.table.selectRow(0);bloqueios.path.setText("C:/outro.txt");assert not bloqueios.unlock.isEnabled()
bloqueios.path.setText(bloqueios.consultado);assert bloqueios.unlock.isEnabled()
captura(bloqueios,"desbloquear-arquivos",(850,455))
bloqueios.close()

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
# O botão Corrigir só é liberado após uma verificação da seleção atual.
assert d.verificar_btn.isEnabled() and not d.corrigir_btn.isEnabled()
with patch.object(d,"executar") as execucao:
    d.verificar_btn.click()
    assert execucao.call_args.args[1]=="evento_verificar"
receber(d,"evento_verificar",("Falha atual","Serviço parado","Spooler"));d.estado()
assert d.corrigir_btn.isEnabled()
with patch("integradas.confirmar",return_value=False),patch.object(d,"executar") as execucao:
    d.corrigir_btn.click();execucao.assert_not_called()
with patch("integradas.confirmar",return_value=True),patch.object(d,"executar") as execucao:
    d.corrigir_btn.click();assert execucao.call_args.args[1]=="evento_corrigir"
d.table.selectRow(1);assert not d.corrigir_btn.isEnabled()
receber(d,"consulta",d.dados);d.table.selectRow(0)

# O ID 19 só é sucesso para a origem reconhecida, não para qualquer evento.
conf=listas["Confiabilidade"]
exemplo={"Date":"2026-12-31 07:03:21","SourceName":"Microsoft-Windows-WindowsUpdateClient","EventIdentifier":19,
         "ProductName":"Atualização cumulativa de segurança para Windows","Message":"Instalação bem-sucedida."}
receber(conf,"consulta",[exemplo,dict(exemplo,SourceName="Outro")])
assert "Atualização instalada" in conf.table.item(0,5).text()
assert "Atualização instalada" not in conf.table.item(1,5).text()
conf.table.selectRow(0);assert "Microsoft-Windows-WindowsUpdateClient" in conf.detalhe.toPlainText()
conf.busca.setText("Atualização instalada");assert not conf.table.isRowHidden(0) and conf.table.isRowHidden(1)
conf.busca.clear()
with TemporaryDirectory() as tmp:
    path=str(Path(tmp)/"confiabilidade.csv")
    with patch("integradas.QFileDialog.getSaveFileName",return_value=(path,"")):conf.exportar()
    with open(path,encoding="utf-8-sig") as f:linhas=list(csv.reader(f,delimiter=";"))
    assert len(linhas[0])==5 and linhas[1][2]=="19"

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
# Novas consultas: registros simulados, sem tocar nas configurações do Windows.
from relatorios_visuais import tela_portas,tela_alteracoes,dialogo,cartao_campos,tabela_campos
from armazenamento import TelaResultadoArmazenamento
rede_visual={"perfis":[{"Name":"Domain","Enabled":"True","DefaultInboundAction":"Block","DefaultOutboundAction":"Allow"},
    {"Name":"Private","Enabled":"True","DefaultInboundAction":"Block","DefaultOutboundAction":"Allow"}],
    "tcp":[{"OwningProcess":42,"State":"Established","LocalAddress":"::1","LocalPort":52001,"RemoteAddress":"2001:db8::2","RemotePort":443},
           {"OwningProcess":43,"State":"Listen","LocalAddress":"0.0.0.0","LocalPort":135}],
    "udp":[{"OwningProcess":42,"LocalAddress":"::","LocalPort":5353}],
    "processos":[{"ProcessId":42,"Name":"chrome.exe","ExecutablePath":"C:/Chrome/chrome.exe"}],
    "regras":[{"nome":"r","titulo":"Regra de exemplo","perfil":"Public","porta":["3389"],"protocolo":"TCP","programa":"Any","servico":"Any","remoto":["Any"]}],"erros":["Perfil público indisponível"]}
portas=tela_portas(w,rede_visual)
assert portas.conexoes.tabela.rowCount()==3 and portas.regras.tabela.rowCount()==1
portas.conexoes.tabela.selectRow(0);assert "2001:db8::2" in portas.conexoes.detalhe.toPlainText()
portas.conexoes.filtro.setCurrentIndex(3)
assert portas.conexoes.tabela.isRowHidden(0) and not portas.conexoes.tabela.isRowHidden(2)
assert not portas.conexoes.detalhe.toPlainText()
portas.conexoes.filtro.setCurrentIndex(0);portas.conexoes.busca.setText("chrome 443")
assert not portas.conexoes.tabela.isRowHidden(0) and portas.conexoes.tabela.isRowHidden(2)
portas.conexoes.busca.clear();portas.conexoes.tabela.selectRow(0)
alter=tela_alteracoes(w,["2026-01-01 10:00\nExemplo de alteração"])
alter.lista.tabela.selectRow(0);assert "Exemplo" in alter.lista.detalhe.toPlainText()
campos,layout=dialogo(w,"Detalhes do diagnóstico","Rede","network",620,450)
layout.addWidget(cartao_campos([("MTU",1500),("RSS",False),("Gateway",None)]))
smart,layout=dialogo(w,"Saúde dos discos","Informações do dispositivo","disk",720,500)
layout.addWidget(tabela_campos([("Modelo","SSD NVMe"),("Temperatura",45),("Saúde",None)]))
duplicados=TelaResultadoArmazenamento(w,{"raiz":"C:/Teste","grandes":[],"vazias":[],"repetidos":[],
    "grupos_duplicados":[{"tamanho":1024,"quantidade":2,"caminhos":["C:/Teste/a.txt","C:/Teste/b.txt"]}],
    "total_grandes":0,"total_vazias":0,"total_repetidos":1,"ignorados":0,"economia":1024,"texto":"Relatório"})
from PySide6.QtWidgets import QTabWidget,QDialog,QPlainTextEdit,QPushButton
abas_duplicados=duplicados.findChild(QTabWidget)
abas_duplicados.setCurrentIndex(2)
lista_duplicados=abas_duplicados.widget(2)
lista_duplicados.tabela.selectRow(0)
assert lista_duplicados.detalhe.toPlainText()=="C:/Teste/a.txt\nC:/Teste/b.txt"
lista_duplicados.busca.setText("inexistente")
assert lista_duplicados.tabela.isRowHidden(0) and not lista_duplicados.detalhe.toPlainText()
lista_duplicados.busca.clear();lista_duplicados.tabela.selectRow(0)

# Confere o contrato real da análise numa pasta temporária, sem remoção.
from threading import Event
from utilitarios import analisar_pasta
with TemporaryDirectory() as tmp:
    raiz=Path(tmp)
    for nome in ("a.txt","b.txt"):
        (raiz/nome).write_bytes(b"conteudo igual")
    analise=analisar_pasta(raiz,1,True,Event(),estruturado=True)
    grupo=analise["grupos_duplicados"][0]
    assert grupo["quantidade"]==2 and grupo["tamanho"]==len(b"conteudo igual")
    assert set(map(Path,grupo["caminhos"]))=={raiz/"a.txt",raiz/"b.txt"}
    assert all(p.read_bytes()==b"conteudo igual" for p in map(Path,grupo["caminhos"]))

# O histórico encaminha os dados exatos, inclusive estado e relatório original.
w.row(["2026-12-31","Verificação simulada","Parcial","Detalhe integral"])
with patch("visual.resultado") as resultado_historico:
    w.table.cellDoubleClicked.emit(0,1)
    resultado_historico.assert_called_once_with(w,"Verificação simulada","Parcial","Registro de 2026-12-31","Detalhe integral")
w.table.removeRow(0)
from visual import showtext,montar_resultado
historico_visual=montar_resultado(w,"Verificação simulada","Parcial","Registro de 2026-12-31","Detalhe integral")
def conferir_relatorio(dlg):
    """Valida o diálogo real sem bloquear a suíte com uma janela modal."""
    dlg.show();app.processEvents()
    detalhe=dlg.findChild(QPlainTextEdit)
    assert detalhe and detalhe.toPlainText()=="Relatório de exemplo\n"*30 and not detalhe.isVisible()
    botao=next(b for b in dlg.findChildren(QPushButton) if b.text()=="Ver detalhes técnicos")
    botao.click();assert detalhe.isVisible()
    botao.click();assert not detalhe.isVisible()
    dlg.hide()
    return QDialog.Accepted
with patch.object(QDialog,"exec",conferir_relatorio):
    showtext(w,"Consulta simulada","Relatório de exemplo\n"*30)

novos=(("portas-conexoes",portas),("alteracoes-defender",alter),("rede-detalhes",campos),("smart-detalhes",smart),("armazenamento-duplicados",duplicados),("historico-detalhes",historico_visual))
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for nome,dlg in novos:
        captura(dlg,nome+"-"+tema,(850,545) if tema=="claro" else (960,560))
    for nome,dlg in (("seguranca",s),("rotas",rotas),("estatisticas",estat),
        ("som",som),("adaptadores",adapt),("limpeza",limp),("windows-update",wu),*((nome,dlg) for nome,dlg in listas.items())):
        captura(dlg,nome+"-"+tema,(850,545) if tema=="claro" else (960,560))
# Falhas não mantêm registros antigos disponíveis.
receber(s,"consulta",RuntimeError("indisponível"));assert "indisponível" in textos(s.cards_widget)
receber(rotas,"consulta",RuntimeError("falha"));assert rotas.table.rowCount()==0 and all(v.text()=="—" for v in rotas.resumos["rotas"])
receber(d,"consulta",RuntimeError("falha"));assert d.table.rowCount()==0 and not d.detalhe.toPlainText()
receber(wu,"updates",RuntimeError("falha"));assert wu.update_table.rowCount()==0
som.receber(RuntimeError("falha"));assert all(v.text()=="—" for v in som.contadores)
print("Consultas: widgets reais, filtros, estados, exportação, proteção e capturas nos dois temas aprovados.")
