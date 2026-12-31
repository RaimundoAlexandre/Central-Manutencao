"""Verifica a gestão de programas, catálogo e resíduos com dados simulados e Qt real."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","windows" if os.name=="nt" else "offscreen")
from PySide6.QtWidgets import QApplication,QScrollArea,QPushButton
from PySide6.QtCore import Qt,QPoint,QPointF
from PySide6.QtGui import QWheelEvent
import idioma
idioma.IDIOMA="pt"
from central import Window
from tema import aplicar_tema
from gerenciar_apps import TelaProgramas,identidades_win_get,formatar_tamanho,formatar_data
from apps_nativos import TelaAppsNativos,APPS,BLOAT
from selecao import Seletor,CATALOGO,CATALOGO_EXTRA
from residuos import PreviaResiduos,remover

from testar_catalogo_winget import testar as testar_catalogo
testar_catalogo()

assert formatar_data("20261223")=="23/12/2026" and formatar_data("20260230") is None
assert formatar_tamanho(None) is None and formatar_tamanho(-1) is None
assert formatar_tamanho(1024)=="1.0 MiB"
pacotes=[["Discord","Discord.Discord","1.0","winget"],
         ["7-Zip","7zip.7zip","26.04","winget"],
         ["Teste","Exemplo.Duplicado","1.0","winget"],
         ["Teste","exemplo.duplicado","2.0","winget"],
         ["Incompleto","Exem…","1.0","winget"]]
assert set(identidades_win_get(pacotes))=={"Discord.Discord","7zip.7zip"}
app=QApplication([]);app.setStyle("Fusion");w=Window(False)
dest=Path(os.environ.get("WINOPTIMUS_CAPTURAS_PROGRAMAS","capturas-programas"));dest.mkdir(parents=True,exist_ok=True)
def captura(dlg,nome):
    """Captura os widgets finais, sem executar operações reais."""
    dlg.show();app.processEvents()
    assert dlg.grab().save(str(dest/(nome+".png")))
d=TelaProgramas(w);d.primeira=False;d.carregadas.update(d.tables)
d.mode="inventario";d.receber([{"DisplayName":n,"DisplayVersion":v,"Publisher":p,"EstimatedSize":size,"InstallDate":"20261201","InstallLocation":r"C:\Program Files\Exemplo"} for n,v,p,size in (("7-Zip","26.04","Igor Pavlov",33000),("Discord","1.0","Discord Inc.",123456),("AMD Chipset Software","7.06","AMD",None),("Steam","2.10","Valve",2400000),("Visual Studio Code","1.109","Microsoft",400000))])
d.tables["inventario"].selectRow(0)
d.mode="upgrade";d.receber([["7-Zip","7zip.7zip","26.00","26.04","winget"]])
d.mode="list";d.receber(pacotes)
assert d.resumos["inventario"].text()=="5" and d.resumos["upgrade"].text()=="1"
d.tabs.setCurrentIndex(2);d.tables["list"].selectRow(0)
assert not d.controls[5].isEnabled()
d.search.setText("Discord");d.marcar_visiveis()
d.search.setText("7-Zip");d.marcar_visiveis()
assert d.marcados("list")==["Discord.Discord","7zip.7zip"]
assert "fora do filtro" in d.status.text()
d.search.clear()
assert not d.tables["list"].item(2,0).flags()&Qt.ItemIsUserCheckable
with patch("gerenciar_apps.confirmar",return_value=False) as c,patch.object(d,"executar") as ex:
    d.acao("list");c.assert_called_once();ex.assert_not_called()
# Uma mudança de versão entre revisão e execução não permite alterar o pacote.
with patch("gerenciar_apps.confirmar",return_value=True),patch.object(d,"executar") as ex,patch("gerenciar_apps.package_rows",return_value=[["Discord","Discord.Discord","9.0","winget"],pacotes[1]]),patch("gerenciar_apps.desinstalar") as uninstall:
    d.acao("list")
    try:ex.call_args.args[0]()
    except RuntimeError:pass
    else:raise AssertionError("Identidade alterada permitida")
    uninstall.assert_not_called()
# Cancelamento nunca encerra o instalador; impede iniciar novos itens.
with patch("gerenciar_apps.confirmar",return_value=True),patch.object(d,"executar") as ex,patch("gerenciar_apps.package_rows",return_value=pacotes),patch("gerenciar_apps.desinstalar") as uninstall:
    d.acao("list");d.parar_lote()
    assert ex.call_args.args[0]()[0]=="Interrompido"
    uninstall.assert_not_called()
d.cancelamento=None
# Falha do WinGet não elimina a aba independente de inventário.
d.tabs.setCurrentIndex(1);d.mode="upgrade";d.receber(RuntimeError("WinGet indisponível"))
assert d.tables["inventario"].rowCount()==5 and d.resumos["upgrade"].text()=="—"
assert not d.controls[4].isEnabled() and "indisponível" in d.status.text()
d.mode="upgrade";d.receber([["7-Zip","7zip.7zip","26.00","26.04","winget"]])
d.tables["upgrade"].selectRow(0);d.tables["upgrade"].item(0,0).setCheckState(Qt.Checked)
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    for i,nome in enumerate(("informacoes","atualizacoes","desinstalacao")):
        d.tabs.setCurrentIndex(i);d.tables[list(d.tables)[i]].selectRow(0)
        captura(d,f"{nome}-{tema}")
    d.resize(850,545);app.processEvents()
    assert d.width()==850,(d.width(),d.minimumSizeHint())
    captura(d,f"compacto-{tema}");d.resize(1040,590)
d.reject()

n=TelaAppsNativos(w);n.first=False;n.resultado({k+"_1.0_x64__exemplo":(v,k) for k,v in list(APPS.items())[:16]})
assert n.lista.count()==16 and not n.remove.isEnabled()
n.filtro.button(1).click();n.marcar()
assert n.selecionados() and all(p.split("_")[0].casefold() in BLOAT for p in n.selecionados())
n.filtro.button(2).click();assert not n.selecionar.isEnabled() and "fora do filtro" in n.notice.text()
with patch("apps_nativos.confirmar",return_value=False) as c,patch.object(n,"executar") as ex:
    n.confirmar();c.assert_called_once();ex.assert_not_called()
n.filtro.button(0).click();n.desmarcar()
for tema in ("escuro","claro"):
    aplicar_tema(app,tema);captura(n,f"nativos-{tema}")
    assert n.lista.visualItemRect(n.lista.item(0)).y()==n.lista.visualItemRect(n.lista.item(1)).y()
n.reject()
with patch("selecao.Seletor.icone_online"):
    cat=Seletor(w,"Instalar aplicativos",[(g,n,k,k) for g,itens in CATALOGO.items() for n,k in itens.items()],pacotes=True,mais=[(g,n,k,k) for g,itens in CATALOGO_EXTRA.items() for n,k in itens.items()])
    cat.busca.setText("Rufus")
    assert any(not it.isHidden() and it.data(Qt.UserRole)[2]=="Rufus.Rufus" for it in cat.itens())
    next(it for it in cat.itens() if it.data(Qt.UserRole)[2]=="Rufus.Rufus").setCheckState(Qt.Checked)
    cat.busca.setText("Chrome");assert cat.selecionados()==["Rufus.Rufus"] and "fora do filtro" in cat.contagem.text()
    cat.busca.clear()
    for tema in ("escuro","claro"):
        aplicar_tema(app,tema);captura(cat,f"catalogo-{tema}")
        assert cat.lista.visualItemRect(cat.lista.item(0)).y()==cat.lista.visualItemRect(cat.lista.item(1)).y()
    cat.reject()
with TemporaryDirectory() as tmp:
    p=Path(tmp)/"Exemplo";p.mkdir();q=Path(tmp)/"Indisponivel"
    with patch("residuos._raizes",return_value=[Path(tmp)]):
        r=PreviaResiduos(w,[("Exemplo",p),("Outra pasta",q)],8,{str(p):(4096,False)})
        assert not r.selecionados() and not r.review.isEnabled()
        r.table.item(0,0).setCheckState(Qt.Checked)
        r.table.item(1,0).setCheckState(Qt.Checked)
        assert r.selecionados()==[("Exemplo",p)]
        r.table.item(1,0).setData(Qt.CheckStateRole,None)
        for tema in ("escuro","claro"):
            aplicar_tema(app,tema);captura(r,f"residuos-{tema}")
        # Identidade muda antes de confirmar: nunca envia a pasta à lixeira.
        with patch("residuos.analisar",return_value=([("Exemplo",p)],1)),patch("residuos.identidade_pasta",return_value=(999,999,999)),patch("send2trash.send2trash") as trash:
            assert remover(r.selecionados(),r.identidades)[0]=="Parcial";trash.assert_not_called()
        r.reject()
# Página integrada real: inventário e WinGet simulados, sem alterações no Windows.
from painel_programas import vinculos_exatos
p=w.painel_programas
p.mode="inventario"
p.receber([{"DisplayName":"7-Zip","DisplayVersion":"26.04","Publisher":"Igor Pavlov","EstimatedSize":33000,"PSPath":"registro-7zip"},
           {"DisplayName":"Sem vínculo","DisplayVersion":"1.0","EstimatedSize":None,"PSPath":"registro-sem-vinculo"}])
p.mode="list";p.receber([["7-Zip","7zip.7zip","26.04","winget"]])
p.mode="upgrade";p.receber([["7-Zip","7zip.7zip","26.04","27.00","winget"]])
assert p.vinculos=={0:"7zip.7zip"} and p.atualizaveis==p.vinculos
assert not vinculos_exatos([("7-Zip","26.04"),("7-Zip","26.04")],p.identidades["list"])
assert p.resumos["espaco"].text().startswith("≥")
assert p.tables["inventario"].cellWidget(0,6) is not None
anterior=p.tables["inventario"].cellWidget(0,6)
p.reconstruir_acoes()
assert anterior.isHidden() and p.tables["inventario"].item(0,6).text()==""
p.marcar_visiveis();assert p.ids_instalados()==["7zip.7zip"]
with patch("painel_programas.JanelaDesinstalacao") as dlg,patch.object(p,"executar") as ex:
    dlg.return_value.alterado=False
    p.desinstalar_instalados();dlg.assert_called_once();ex.assert_not_called()
assert [p.tabs.tabText(i) for i in range(p.tabs.count())]==["Programas instalados","Instalar aplicativos","Aplicativos nativos","Resíduos"]
assert p.selecionar.text()=="Marcar todos"
# A prévia integrada não é um diálogo a fechar, e a análise sempre deixa estado terminal.
p.tabs.setCurrentIndex(3);p.mode="residuos";p.status.setText("Em andamento…")
p.receber(([],0,{}))
assert "Análise concluída" in p.status.text() and "nenhum registro" in p.status.text()
assert p.previa.table is None and not p.previa.findChildren(QPushButton)
p.tabs.setCurrentIndex(0);p.tabs.setCurrentIndex(3)
assert "Análise concluída" in p.status.text()
for tema in ("escuro","claro"):
    aplicar_tema(app,tema);captura(w,f"residuos-integrados-sem-registros-{tema}")
p.receber(([],4,{}));assert "Análise concluída" in p.status.text() and "0 possível" in p.status.text()
with patch("painel_programas.resultado"):
    p.receber(RuntimeError("Falha de consulta"))
assert p.previa is None and "não concluída" in p.status.text()
p.tabs.setCurrentIndex(0)
with patch("painel_programas.comando",return_value=["C:/Exemplo/uninstall.exe"]):
    p.reconstruir_acoes();assert len(p.alvos)==2 and p.alvos[1][1] is None
    p.marcar_visiveis();assert len(p.alvos_selecionados())==2
    p.limpar_selecao()
p.reconstruir_acoes()
from desinstalacao import comando,desinstalar_alvos
from desinstalacao_ui import JanelaDesinstalacao
registro={"DisplayName":"Exemplo","PSPath":"registro-exemplo","UninstallString":r'"C:\Program Files\Exemplo\uninstall.exe" /remove'}
with patch("desinstalacao._exe_seguro",return_value=True):
    assert comando(registro)[1:]==["/remove"]
    assert comando({**registro,"UninstallString":"cmd.exe /c echo teste"}) is None
with patch("desinstalacao.inventario_completo",side_effect=[[registro],[]]),patch("desinstalacao.comando",return_value=["C:/Exemplo/uninstall.exe"]),patch("desinstalacao.subprocess.run") as proc,patch("desinstalacao.registrar_removidos"),patch("desinstalacao.analisar_detalhado",return_value=([],0,{})),patch("desinstalacao.chaves_residuais",return_value=[]):
    proc.return_value.returncode=0
    assert desinstalar_alvos([(registro,None)],True)[1]==[registro]
    assert proc.call_args.kwargs["shell"] is False
with patch("desinstalacao.inventario_completo",return_value=[{**registro,"DisplayName":"Outro"}]),patch("desinstalacao.subprocess.run") as proc:
    assert not desinstalar_alvos([(registro,None)],True)[1];proc.assert_not_called()
with patch("desinstalacao.inventario_completo",return_value=[registro]),patch("desinstalacao.comando",return_value=["C:/Exemplo/uninstall.exe"]),patch("desinstalacao.subprocess.run") as proc,patch("desinstalacao.analisar_detalhado") as analisar:
    proc.return_value.returncode=3010
    assert not desinstalar_alvos([(registro,None)],True)[1];analisar.assert_not_called()
with patch("desinstalacao.inventario_completo",side_effect=[[registro],[registro],[]]),patch("desinstalacao.comando",return_value=["C:/Exemplo/uninstall.exe"]),patch("desinstalacao.subprocess.run") as proc,patch("desinstalacao.time.sleep"),patch("desinstalacao.registrar_removidos"):
    proc.return_value.returncode=0
    assert desinstalar_alvos([(registro,None)],False)[1]==[registro]
with patch("desinstalacao.inventario_completo",return_value=[registro]),patch("desinstalacao.comando",return_value=["C:/Exemplo/uninstall.exe"]),patch("desinstalacao.subprocess.run") as proc,patch("desinstalacao.time.sleep"),patch("desinstalacao.analisar_detalhado") as analisar:
    proc.return_value.returncode=0
    pendente=desinstalar_alvos([(registro,None)],True)
    assert not pendente[1] and "sem erro" in pendente[0][0]
    analisar.assert_not_called()
for tema in ("escuro","claro"):
    aplicar_tema(app,tema);dlg=JanelaDesinstalacao(p,[(registro,None)]);captura(dlg,f"desinstalacao-integrada-{tema}")
    dlg.modo_profundo=True;dlg.receber(pendente)
    assert dlg.lista.count()==1 and "não executada" in dlg.nota.text() and dlg.acao.isHidden()
    captura(dlg,f"desinstalacao-pendente-{tema}");dlg.reject()
p.limpar_selecao()
# Reproduz lista extensa, roda interna e propagação no limite de rolagem.
p.mode="inventario"
p.receber([{"DisplayName":f"Aplicativo de teste {i:02d}","DisplayVersion":"1.0",
            "Publisher":"Exemplo","EstimatedSize":1024,"PSPath":f"registro-teste-{i}"} for i in range(60)])
def roda(widget,delta):
    """Gera evento de roda real no widget Qt; sem alterar programas do Windows."""
    pos=widget.rect().center()
    evento=QWheelEvent(QPointF(pos),QPointF(widget.mapToGlobal(pos)),QPoint(),QPoint(0,delta),
                      Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False)
    QApplication.sendEvent(widget,evento);app.processEvents()
for tema in ("escuro","claro"):
    aplicar_tema(app,tema);w.go("programas");p.tabs.setCurrentIndex(0)
    for largura,altura in ((1280,720),(850,545)):
        w.resize(largura,altura);w.show();app.processEvents()
        pagina=w.stack.currentWidget();tabela=p.tables["inventario"]
        assert not isinstance(pagina,QScrollArea)
        pai=p.parentWidget()
        while pai is not None:
            assert not isinstance(pai,QScrollArea),"A página ainda tem contêiner rolável"
            pai=pai.parentWidget()
        fixos=[*p.resumos.values(),p.search,p.tabs.tabBar(),p.status,p.controls[0],p.controls[6]]
        fixos=[x for x in fixos if x.isVisible()]
        def posicoes():
            return [(x.mapTo(pagina,QPoint()).y(),x.height()) for x in fixos]
        antes=posicoes()
        assert all(y>=0 and y+h<=pagina.height() for y,h in antes),(largura,altura,antes,pagina.height())
        barra=tabela.verticalScrollBar();assert barra.maximum()>0 and tabela.viewport().height()>0
        barra.setValue(0);roda(tabela.viewport(),-120)
        assert barra.value()>0,"A lista interna não rolou"
        barra.setValue(barra.maximum());roda(tabela.viewport(),-120);roda(p,-120)
        assert posicoes()==antes and barra.value()==barra.maximum(),"A página se deslocou"
        barra.setValue(0);roda(tabela.viewport(),120);roda(p,120)
        assert posicoes()==antes and barra.value()==0
        assert w.grab().save(str(dest/f"pagina-programas-{tema}-{largura}.png"))
# Atualização incremental em widgets reais: não refaz a consulta WinGet sem alteração.
from painel_programas import consulta_incremental,assinatura_inventario
base=[{"DisplayName":f"Aplicativo {i:02d}","DisplayVersion":"1.0","Publisher":"Teste",
       "PSPath":f"reg-{i}","UninstallString":r"C:\\Teste\\uninstall.exe"} for i in range(35)]
with patch("painel_programas.consultar",return_value=(list(reversed(base)),None)) as consulta:
    assert consulta_incremental(assinatura_inventario(base)) is None
    consulta.assert_called_once_with("inventario",False)
mudar=[dict(x) for x in base if x["PSPath"]!="reg-3"]
mudar[4]["DisplayVersion"]="2.0";mudar.append({"DisplayName":"Aplicativo Novo","DisplayVersion":"1.0","PSPath":"novo"})
with patch("painel_programas.consultar",side_effect=[(mudar,None),([],None),RuntimeError("WinGet")]):
    upd=consulta_incremental(assinatura_inventario(base))
assert upd[0]==mudar and isinstance(upd[1]["upgrade"],RuntimeError)
with patch("painel_programas.comando",return_value=[r"C:\\Teste\\uninstall.exe"]):
    p.mode="inventario";p.receber(base)
    p.search.setText("Aplicativo");p.ordem.setCurrentIndex(0)
    t=p.tables["inventario"];item=t.item(10,0);widget=t.cellWidget(10,6);item.setCheckState(Qt.Checked);t.selectRow(10)
    t.verticalScrollBar().setValue(min(8,t.verticalScrollBar().maximum()));rolagem=t.verticalScrollBar().value()
    p.receber_monitor(None);assert t.item(10,0) is item
    p.receber_monitor(RuntimeError("Consulta temporariamente indisponível"));assert t.rowCount()==len(base)
    p.receber_monitor((mudar,{"list":([],None),"upgrade":([],None)}))
    assert t.rowCount()==len(mudar) and p.search.text()=="Aplicativo" and p.ordem.currentIndex()==0
    assert item.checkState()==Qt.Checked and item.data(Qt.UserRole+2)=="reg-10" and t.currentItem() is item
    assert t.cellWidget(item.row(),6) is widget
    assert t.verticalScrollBar().value()==rolagem
    assert not any(t.item(i,0).data(Qt.UserRole+2)=="reg-3" for i in range(t.rowCount()))
    # Identidade alterada só no comando não conserva uma marca desatualizada.
    muda_comando=[dict(x) for x in mudar]
    next(x for x in muda_comando if x["PSPath"]=="reg-10")["UninstallString"]=r"C:\\Outro\\novo.exe"
    p.receber_monitor((muda_comando,{"list":([],None),"upgrade":([],None)}));assert item.checkState()==Qt.Unchecked
    # O timer não funciona fora da aba ou quando a janela está oculta.
    w.live=True;p.estado_monitor();assert p.timer_inventario.isActive() and p.timer_inventario.interval()==60_000
    from time import monotonic,sleep
    def aguardar_monitor():
        fim=monotonic()+5
        while p.monitor_job and monotonic()<fim:app.processEvents();sleep(.01)
        assert p.monitor_job is None
    with patch("painel_programas.consulta_incremental",return_value=None) as consulta:
        p.monitorar_inventario();j=p.monitor_job;assert j is not None and p.job is None
        p.monitorar_inventario();assert p.monitor_job is j
        aguardar_monitor();consulta.assert_called_once()
    with patch("painel_programas.consulta_incremental",return_value=([],{"list":([],None),"upgrade":([],None)})):
        p.monitorar_inventario();p.geracao_inventario+=1
        aguardar_monitor();assert t.rowCount()==len(mudar),"Resultado obsoleto aplicado."
    p.hide();app.processEvents();assert not p.timer_inventario.isActive()
    w.live=False;p.show();app.processEvents()
# Catálogo integrado: páginas limitadas, seleção persistente e falha não destrutiva.
from catalogo_integrado import CatalogoIntegrado
from catalogo_winget import Modelo, Consulta, PAGINA
from time import time
with patch("selecao.Seletor.icone_online"), patch.object(w,"worker") as worker:
    ampliado=CatalogoIntegrado(p)
    assert ampliado.lista.count()<=PAGINA
    worker.assert_not_called()
    remotos=tuple((f"Aplicativo {i}",f"Teste.App{i}","1.0") for i in range(500))
    ampliado.receber_catalogo((Modelo(ampliado.curados,remotos),Consulta(remotos,time())))
    assert ampliado.lista.count()==PAGINA
    primeiro=ampliado.lista.item(0)
    ident=primeiro.data(Qt.UserRole)[2]
    primeiro.setCheckState(Qt.Checked)
    ampliado.mudar_pagina(1)
    assert ampliado.lista.count()<=PAGINA and ampliado.selecionados()==[ident]
    ampliado.busca.setText("Teste.App499")
    ampliado.aplicar_filtro()
    assert ampliado.lista.count()==1 and ampliado.selecionados()==[ident]
    ampliado.receber_catalogo(RuntimeError("Sem fonte"))
    assert ampliado.lista.count()==1 and ampliado.selecionados()==[ident]
    ampliado.desmarcar()
    assert not ampliado.selecionados()
    ampliado.hide();ampliado.deleteLater()
w.close()
print("Programas: inventário independente, seleção, revalidação, catálogo, nativos, resíduos e capturas aprovados.")
