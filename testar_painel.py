"""Validação do painel novo, navegação, cache e fluxos sem ações administrativas."""
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
# O teste exige 1280×720 lógicos, inclusive em runners com tela menor.
# Offscreen usa os widgets e fontes Qt reais sem limitação do monitor virtual.
os.environ["QT_QPA_PLATFORM"]=os.environ.get("WINOPTIMUS_QT_PLATFORM","offscreen")
if os.name=="nt":
    os.environ.setdefault("QT_QPA_FONTDIR",str(Path(os.environ["WINDIR"])/"Fonts"))
import idioma
idioma.IDIOMA="pt"
assert idioma.tr("Identificar arquivos bloqueados")=="Desbloquear arquivos em uso"
assert idioma.tr("Recuperar arquivos apagados")=="Recuperar arquivos excluídos"

from PySide6.QtWidgets import QApplication,QWidget,QScrollArea
from PySide6.QtTest import QTest
from central import Window
from catalogo_acoes import PAGINAS,GRUPO_ACAO,INTERNAS,INDICES,registros_busca
from sistema import ACTIONS,GROUPS
from dicas import DICAS
from tema import aplicar_tema,folha
from navegacao import alterar_tema
from selecao import Seletor,ler_favoritos
import analise_rapida as ar
from dashboard import ATALHOS,CATEGORIAS

assert set(ACTIONS)==set(GRUPO_ACAO) and len(ACTIONS)==80
assert sum(map(len,GROUPS.values()))==69 and len(INTERNAS)==11
assert set(GRUPO_ACAO.values()) <= set(INDICES)
registros=registros_busca(DICAS)
for removida in ("Gerenciar discos","Otimizar discos"):
    assert removida not in ACTIONS and removida not in DICAS
    assert all(x[2]!=removida for x in registros)
for mantida in ("Analisar armazenamento","Saúde dos discos","Verificar disco","Reparar disco","Recuperar arquivos apagados"):
    assert mantida in ACTIONS
assert len({x[2] for x in registros})==69
for filhao,pai in INTERNAS.items():
    assert filhao in next(x[3] for x in registros if x[2]==pai)

# A análise tolera falhas parciais; nenhuma indisponibilidade é marcada saudável.
simulado={k:(lambda:("sucesso","Resultado de teste")) for k,_ in ar.ITENS}
def falhar():raise RuntimeError("Consulta indisponível")
simulado["seguranca"]=falhar
etapas=[]
with patch.dict(ar.CONSULTAS,simulado):
    dados=ar.analisar(etapas.append)
assert etapas==list(range(1,8))
assert ar.resumir(dados)["nota"]==100 and ar.resumir(dados)["avaliados"]==6
from copy import deepcopy
parcial=deepcopy(dados)
parcial["resultados"]["discos"]=["aviso","Atenção"]
parcial["resultados"]["limpeza"]=["aviso","1 MiB • parcial"]
assert ar.resumir(parcial)["nota"]==90 and ar.resumir(parcial)["contagem"]["neutro"]==2
sem_dados=deepcopy(dados)
sem_dados["resultados"]={k:["neutro","Indisponível"] for k,_ in ar.ITENS}
assert ar.resumir(sem_dados)["nota"] is None
assert dados["resultados"]["seguranca"]==["neutro","Indisponível"]
assert ar.validar(dados) is dados
assert ar.validar({"schema":1,"data":float("nan"),"resultados":dados["resultados"]}) is None
with patch("sistema.dados_discos",return_value=[{"HealthStatus":0},{"HealthStatus":5}]):
    assert ar._discos()[0]=="neutro"
with patch("sistema.dados_discos",return_value=[{"HealthStatus":2}]):
    assert ar._discos()[0]=="aviso"
with patch("sistema.package_rows",return_value=[]) as consulta:
    assert ar._programas()[0]=="neutro"
    consulta.assert_called_once_with("upgrade",timeout=20)
with patch("consultas_windows.volumes_locais",return_value=[
    {"DriveLetter":"C","Size":100,"SizeRemaining":25},
    {"DriveLetter":"D","Size":300,"SizeRemaining":120},
    {"DriveLetter":"C","Size":100,"SizeRemaining":25},
    {"DriveLetter":"E","Size":0,"SizeRemaining":1},
]):
    assert ar.volumes_locais()==[("C:",100,25),("D:",300,120)]

app=QApplication([]);app.setStyle("Fusion")
from testar_fonte_qt import verificar_fonte
verificar_fonte()
destino=Path(os.environ.get("WINOPTIMUS_CAPTURAS_PAINEL","capturas-painel"));destino.mkdir(parents=True,exist_ok=True)
with TemporaryDirectory() as tmp,patch("dashboard.DATA",Path(tmp)),patch("analise_rapida.analisar") as consulta:
    cache=Path(tmp)/"analise_rapida.json"
    assert ar.ler_cache(cache) is None
    w=Window(False);w.show();app.processEvents()
    # Rótulos de servidor não exibem host técnico e preservam a identidade real.
    rede=w.painel_rede
    fixture=[{"cidade":"Fortaleza","pais":"BR","machine":"a.measurement-lab.org"},
             {"cidade":"Fortaleza","pais":"BR","machine":"b.measurement-lab.org"}]
    rede.receber_servidores(fixture);rede.combo.hidePopup()
    assert rede.combo.itemText(1)=="Fortaleza · BR · Servidor 1"
    assert rede.combo.itemText(2)=="Fortaleza · BR · Servidor 2"
    assert rede.combo.itemData(1)==fixture[0]["machine"] and rede.combo.itemData(2)==fixture[1]["machine"]
    rede.combo.clear();rede.combo.addItem("Servidor automático",None)
    consulta.assert_not_called()
    assert not cache.exists() and not w.analise_ativa
    with patch.object(w,"start") as start:
        for (k,_),b in zip(CATEGORIAS,w.categorias_cards):
            b.click();assert w.pagina_atual==k
        start.assert_not_called()
        for (titulo,_,acao,pagina),b in zip(ATALHOS,w.atalhos_cards):
            b.click()
            if acao:start.assert_called_with(acao)
            else:assert w.pagina_atual==pagina
    # Hardware seleciona a aba certa e o relatório abre direto.
    w.sistema_tabs.setCurrentIndex(1)
    next(b for item,b in zip(ATALHOS,w.atalhos_cards) if item[0]=="Hardware").click()
    assert w.pagina_atual=="sistema" and w.sistema_tabs.currentIndex()==0
    with patch.object(w,"hardware_detalhes") as direto:
        w.hardware_resumo.btn_relatorio.click();direto.assert_called_once_with("Processador")
    w.go("sobre")
    assert w.canal_autor.toolTip()=="https://www.youtube.com/@alexandregaldino5508"
    # Atalho Rede navega, sem diagnóstico nem confirmação; diagnóstico explícito
    # no setor usa o fluxo existente, sem confirmação redundante.
    with patch.object(w,"confirm") as confirmar,patch.object(rede,"consultar") as consultar:
        next(b for item,b in zip(ATALHOS,w.atalhos_cards) if item[0]=="Rede").click()
        assert w.pagina_atual=="rede";consultar.assert_not_called();confirmar.assert_not_called()
        rede.btn_diag.click();consultar.assert_called_once();confirmar.assert_not_called()
    assert not rede.vel.medido
    rede.vel.mostrar("Download",1250)
    assert rede.vel.medido and rede.vel.escala>=1250
    rede.vel.reiniciar();assert not rede.vel.medido
    # Proteção: seleção individual, autorização explícita e cancelamento sem mutação.
    import protecao as prot
    pp=w.painel_protecao;pp.autorizadas=set()
    assert not pp.timer.isActive() and not pp.corrigir.isEnabled()
    assert all(v.text()=="—" for v in pp.numeros.values())
    assert pp.arte_protecao.currentIndex()==0
    assert all(not pp.arte_protecao.widget(i).pixmap().isNull() for i in (0,2))
    # Botão, catálogo e favoritos passam pelo mesmo despachante. Não há consulta real nos testes.
    assert pp.analisar.property("acao")=="Analisar proteção"
    with patch.object(pp,"analisar_agora") as analisar:
        pp.analisar.click();analisar.assert_not_called()
        with patch.object(w,"live",True):
            pp.analisar.click();analisar.assert_called_once()
            analisar.reset_mock()
            w.start("Analisar proteção");analisar.assert_called_once()
    assert w.pagina_atual=="protecao"
    assert pp.vistas.currentIndex()==0
    pp.alternar_alertas.click();assert pp.vistas.currentIndex()==1
    pp.modo="monitor"
    pp.receber({"status":{"AntivirusEnabled":True,"RealTimeProtectionEnabled":True},
                "pref":{"path":["C:\\","D:\\"],"process":[],"ext":[]},"erros":[]})
    assert pp.table.rowCount()==2
    pp.table.selectRow(0);assert pp.corrigir.isEnabled()
    with patch("painel_protecao.confirmar",return_value=False),patch.object(pp,"iniciar") as iniciar:
        pp.corrigir.click();iniciar.assert_not_called()
    with patch("painel_protecao.confirmar",return_value=True),patch("protecao.salvar_autorizadas") as salvar:
        pp.ignorar.click();salvar.assert_called_once();assert len(pp.autorizadas)==1
    pp.table.selectRow(0)
    with patch.object(pp,"iniciar") as iniciar:
        pp.verificar.click();iniciar.assert_called_once()
    pp.outros=[prot.Achado("arquivo",r"C:\ProgramData\amostra.dll","Confirmado","Arquivo com hash conhecido","Simulação local", "arquivo",{"sha":"teste"})]
    pp.render()
    # Revisões isoladas continuam visíveis, mas não contam como alertas nem permitem correção.
    pp.outros.append(prot.Achado("processos","Processo simulado","Revisão","Processo a revisar","Indício isolado"))
    pp.outros.append(prot.Achado("ameaca","123","Alto","Ameaça ativa reportada pelo Defender","Simulação", "defender"))
    pp.render();app.processEvents()
    assert pp.table.columnWidth(0)>=120 and pp.table.columnWidth(1)>=285
    assert "1 para revisão" in pp.resumo.text() and "3 alerta(s)" in pp.resumo.text()
    assert pp.arte_protecao.currentIndex()==2
    assert all("|" not in pp.table.item(i,2).text() for i,x in enumerate(pp.rows) if x.tipo=="exclusao")
    # Os cartões filtram sem alterar o total geral nem autorizações.
    total_linhas=pp.table.rowCount()
    pp.cartoes["Revisão"].click()
    assert pp.table.rowCount()==1 and pp.rows[0].risco=="Revisão"
    assert "3 alerta(s)" in pp.resumo.text() and pp.numeros["Revisão"].text()=="1"
    pp.cartoes["Revisão"].click()
    assert pp.table.rowCount()==total_linhas and pp.filtro is None
    i=next(i for i,x in enumerate(pp.rows) if x.risco=="Revisão");pp.table.selectRow(i)
    assert pp.verificar.isEnabled() and not pp.corrigir.isEnabled()
    assert "não confirma malware" in pp.detalhe.toPlainText()
    i=next(i for i,x in enumerate(pp.rows) if x.tipo=="ameaca");pp.table.selectRow(i)
    assert not pp.ignorar.isEnabled()
    i=next(i for i,x in enumerate(pp.rows) if x.tipo=="arquivo");pp.table.selectRow(i)
    assert not pp.ignorar.isEnabled() and pp.corrigir.isEnabled()
    for tema_protecao in ("escuro","claro"):
        aplicar_tema(app,tema_protecao);app.processEvents()
        assert pp.table.columnWidth(1)>=285
        assert pp.grab().save(str(destino/f"protecao-{tema_protecao}.png"))
    # Uma análise parcial só descarta revisão revalidada; conserva os demais alertas.
    revisao=next(x for x in pp.outros if x.risco=="Revisão")
    pp.modo="analisar"
    pp.receber(prot.ResultadoAuditoria([],["Consulta parcial simulada"],0,[],[revisao.chave]))
    assert revisao not in pp.outros and any(x.risco=="Confirmado" for x in pp.outros)
    # Pendências não alteram contagem de risco e consulta é individual.
    pend=prot.PendenciaArquivo(r"C:\ProgramData\pendente.exe","Acima do limite de 32 MiB por arquivo",40*1024*1024)
    hashes=prot.ResultadoHashes([],11,[pend],0,10)
    pp.modo="analisar"
    pp.receber(prot.ResultadoAuditoria(list(pp.estado_rows+pp.outros),["Há candidatos não verificados"],11,[],hashes=hashes,erros_fontes=[]))
    assert pp.pendencias_btn.text()=="Pendências (1)" and "Análise parcial" in pp.status.text()
    alertas=pp.table.rowCount();pp.pendencias_btn.click();app.processEvents()
    assert pp.exibindo_pendencias and pp.pendencias_table.rowCount()==1 and pp.table.rowCount()==alertas
    assert not pp.pendencias_verificar.isEnabled()
    pp.pendencias_table.selectRow(0)
    assert pp.pendencias_verificar.isEnabled() and pend.caminho in pp.pendencias_detalhe.toPlainText()
    with patch.object(pp,"_ocupado",return_value=True):
        pp.pendencias_verificar.click();assert "Aguarde" in pp.resultado_pendencia.text()
    pp.pendencia_alvo=pend;pp.modo="pendencia";pp.receber(prot.ResultadoPendente(pend.caminho,pend))
    assert "Não verificado" in pp.resultado_pendencia.text() and pp.selecionado_pendente()==pend
    with patch.object(pp,"iniciar") as iniciar,patch.object(prot,"verificar_pendencia",return_value=prot.ResultadoPendente(pend.caminho,None)) as individual:
        pp.pendencias_verificar.click();iniciar.assert_called_once()
        modo,fn,msg=iniciar.call_args.args;assert modo=="pendencia"
        pp.modo=modo;pp.receber(fn());individual.assert_called_once_with(pend)
    assert not pp.pendencias and pp.hashes_verificados==11 and "Análise parcial" not in pp.status.text()
    assert pp.table.rowCount()==alertas
    pp.mostrar_pendencias(False);assert not pp.exibindo_pendencias
    pp.alternar_alertas.click();assert pp.vistas.currentIndex()==0
    w.go("inicio")
    # Um clique inicia um worker; cliques repetidos não disparam outro.
    with patch.object(w,"worker") as worker:
        w.analisar_btn.click();assert w.analise_ativa and not w.analisar_btn.isEnabled()
        w.analisar_btn.click();worker.assert_called_once()
        fn,callback=worker.call_args.args
        consulta.return_value=dados
        assert fn()==dados
        consulta.assert_called_once()
        w.analise_sinal.etapa.emit(3);app.processEvents()
        assert w.analise_progresso.value()==3
        callback(dados)
        consulta.reset_mock()
    assert not w.analise_ativa and w.analisar_btn.isEnabled()
    assert ar.ler_cache(cache)==dados
    assert "6/7" in w.analise_resumo.text()
    assert w.analise_nota.nota==100 and not w.analise_progresso.isVisible()
    w.analise_detalhes.click();app.processEvents()
    assert w.analise_stack.currentIndex()==1
    assert w.analise_scroll.verticalScrollBar().maximum()>0
    w.analise_scroll.verticalScrollBar().setValue(w.analise_scroll.verticalScrollBar().maximum())
    assert w.analisar_btn.isVisible() and w.analise_detalhes.isVisible()
    w.analise_detalhes.click();assert w.analise_stack.currentIndex()==0
    consulta.assert_not_called()
    with patch.object(w,"worker") as worker:
        w.busy=True;w.analisar_btn.click();worker.assert_not_called();w.busy=False
    # Favorito interno antigo continua resolvendo para o painel-pai.
    fav=Path(tmp)/"favoritos.json";fav.write_text('["Buscar pacote","Planos de energia","Gerenciar discos","Otimizar discos"]',encoding="utf8")
    assert ler_favoritos(fav,ACTIONS)=={"Instalar aplicativos","Energia"}
    dlg=Seletor(w,"Ferramentas e favoritos",registros,favoritos=set())
    dlg.busca.setText("Planos de energia");assert dlg.abrir.isEnabled()
    dlg.aceitar();assert dlg.escolha=="Energia"
    dlg.deleteLater()
    # Dados simulados claros para inspeção; nenhum resultado vem de consulta real.
    w.got_hw({"Windows":"Windows 11 • dados simulados","CPU":"AMD Ryzen 5 5500","RAM":"8 GB 2667 MT/s, 8 GB 2667 MT/s","GPU":"GPU de teste | driver 32.0.0.0","Placa-mãe":"Placa de teste","Discos":"NVMe 512 GB","Rede":"Adaptador de teste"})
    w.got_sensor(({"uso":42,"temp":46},[("C:",512*2**30,250*2**30),("D:",1024*2**30,800*2**30)]))
    with patch.object(w,"worker"):
        w.counter=1;w.reading=False;w.tick()
    assert "2 un." in w.metrics[3][2].text()
    assert "C:" in w.metrics[3][2].toolTip() and "D:" in w.metrics[3][2].toolTip()
    # Capturas representativas: misturam resultados reais possíveis, com avisos
    # e dados inconclusivos, sem alterar o cache persistido pelo teste.
    from painel_analise import mostrar_analise
    visual_dados=deepcopy(dados)
    visual_dados["resultados"]={
        "limpeza":["info","416,4 KiB • elegível"],"inicio":["info","15 entradas registradas"],
        "seguranca":["sucesso","Defender ativo"],"dispositivos":["sucesso","161 com estado OK"],
        "discos":["neutro","Saúde não confirmada"],"espaco":["info","2 un. • 104,4 GiB livres"],
        "programas":["aviso","16 atualizações identificadas"]}
    mostrar_analise(w,visual_dados)
    # O redesenho utiliza o inventário real já recebido e os mesmos IDs de ações.
    assert w.hardware_resumo.dados["CPU"]=="AMD Ryzen 5 5500"
    from detalhes import capacidade_ram,cartoes_hardware
    assert capacidade_ram(dict(cartoes_hardware(w.hardware_resumo.dados))["Memória RAM"])=="16 GB • 2 módulo(s)"
    hw=w.hardware_resumo
    hw.receber_volumes([("C:",100*2**30,25*2**30)])
    barra=hw.volume_widgets[0];assert barra.value()==75
    hw.receber_volumes([("C:",100*2**30,30*2**30)])
    assert hw.volume_widgets[0] is barra and barra.value()==70

    assert capacidade_ram({"Módulo 1":"8 GB","Módulo 2":"N/D"})=="Capacidade não confirmada"
    from ilustracoes import PASTA
    from PySide6.QtGui import QPixmap
    for nome in ("pc","monitor","escudo","velocimetro","restauracao","windows"):
        assert not QPixmap(str(PASTA/(nome+".png"))).isNull(),nome
    w.go("sistema");assert w.sistema_tabs.count()==2
    w.sistema_tabs.setCurrentIndex(1);w.sistema_tabs.setCurrentIndex(0)
    w.go("otimizacao");tabs=w.otimizacao_tabs;p=w.painel_otimizacoes
    assert [tabs.tabText(i) for i in range(tabs.count())]==["Desempenho","Inicialização","Energia","Personalização","Privacidade"]
    with patch.object(w,"worker") as worker:
        p.receber(("teste",{"tarefas":(1,None,None),"relogio":(None,None,None),"alinhamento":(0,None,None),"pesquisa":(None,None,None)}))
        tabs.setCurrentIndex(3);app.processEvents()
        assert p.grupo=="personalizacao" and p.rows["relogio"][0].isVisible() and p.rows["pesquisa"][0].isHidden()
        p.rows["relogio"][1].click();assert "relogio" in p.pendentes()
        tabs.setCurrentIndex(4);app.processEvents()
        assert p.grupo=="privacidade" and p.rows["pesquisa"][0].isVisible() and p.rows["relogio"][0].isHidden()
        assert "relogio" in p.pendentes()
        p.repor();assert not p.pendentes();worker.assert_not_called()
        tabs.setCurrentIndex(0)
    # Registra a matriz completa, não interrompe na primeira página.
    def limites(pagina):
        """Diagnóstico das larguras reais: evita adivinhar a causa em outra máquina."""
        itens=pagina.widget().findChildren(QWidget)
        return {"widgets":sorted(((x.minimumSizeHint().width(),type(x).__name__,getattr(x,"text",lambda:"")()[:80]) for x in itens if x.isVisible()),reverse=True)[:6],
                "layout": [(type(item.layout() or item.widget()).__name__,item.minimumSize().width()) for i in range(pagina.widget().layout().count()) if (item:=pagina.widget().layout().itemAt(i))],
                "area":pagina.widget().minimumSizeHint().width(),"viewport":pagina.viewport().width()}
    falhas_layout=[]
    for tema in ("escuro","claro"):
        with patch("navegacao.salvar_tema"):
            alterar_tema(w,tema)
        QTest.qWait(50)  # Processa a repolimentação dos widgets antes de medir.
        assert w.tema_config.currentData()==tema
        assert w.minimumWidth()==850 and w.minimumHeight()==545
        for tamanho in ((1280,720),(1024,650),(850,600)):
            w.resize(*tamanho)
            for chave,_,_ in PAGINAS:
                w.go(chave);app.processEvents()
                assert w.stack.currentIndex()==INDICES[chave]
                if (w.width(),w.height())!=tamanho:
                    falhas_layout.append((tema,chave,tamanho,"janela",w.size(),w.minimumSizeHint()))
                if chave=="reversao" and w.painel_reversao.colunas!=(2 if tamanho[0]==1280 else 1):
                    falhas_layout.append((tema,chave,tamanho,"colunas",w.painel_reversao.colunas))
                pagina=w.stack.currentWidget()
                assert isinstance(pagina,QScrollArea)==(chave=="inicio")
                areas=([pagina] if isinstance(pagina,QScrollArea) else
                       [a for a in pagina.findChildren(QScrollArea,"conteudoModerno") if a.isVisible()])
                for area in areas:
                    if area.horizontalScrollBar().maximum():
                        falhas_layout.append((tema,chave,tamanho,"rolagem horizontal",area.horizontalScrollBar().maximum(),limites(area)))
                if chave=="sobre":
                    assert w.canal_autor.isVisible() and w.canal_autor.width()>=260
                    assert all(w.canal_autor.rect().contains(c.geometry()) for c in w.canal_autor.findChildren(QWidget) if c.isVisible())
                if tamanho==(1280,720) and chave!="inicio":
                    assert w.grab().save(str(destino/f"modernizado-{chave}-{tema}.png"))
                    if chave=="otimizacao":
                        for idx,nome in ((3,"personalizacao"),(4,"privacidade")):
                            tabs.setCurrentIndex(idx);app.processEvents()
                            assert w.grab().save(str(destino/f"modernizado-{nome}-{tema}.png"))
                        tabs.setCurrentIndex(0)
            w.go("inicio");app.processEvents()
            altura=w.analise_stack.height();w.analise_detalhes.click();app.processEvents()
            assert w.analise_stack.height()==altura and w.analise_scroll.verticalScrollBar().maximum()>0
            assert w.analise_scroll.widget().width()<=w.analise_scroll.viewport().width()
            w.analise_detalhes.click();app.processEvents()
            if tamanho==(1280,720):
                if w.stack.currentWidget().verticalScrollBar().maximum() or w.nav_scroll.verticalScrollBar().maximum():
                    falhas_layout.append((tema,tamanho,"rolagem vertical inicial",w.stack.currentWidget().verticalScrollBar().maximum(),w.nav_scroll.verticalScrollBar().maximum(),w.central_painel.direction(),w.stats.columnCount()))
                assert w.grab().save(str(destino/f"inicio-{tema}.png"))
                w.alternar_categorias.click();app.processEvents()
                assert all(b.isVisible() for b in w.categorias_cards)
                assert w.stack.currentWidget().verticalScrollBar().maximum()==0, "Mais: rolagem externa em 1280x720"
                assert w.grab().save(str(destino/f"inicio-expandido-{tema}.png"))
                w.alternar_categorias.click();QTest.qWait(50)  # A mudança de altura agenda outro layout.
                altura=w.analise_stack.height();w.analise_detalhes.click();QTest.qWait(50)
                assert w.analise_stack.height()==altura and w.analise_scroll.verticalScrollBar().maximum()>0, (altura,w.analise_stack.height(),w.analise_scroll.verticalScrollBar().maximum())
                assert w.analise_scroll.horizontalScrollBar().maximum()==0
                w.analise_scroll.verticalScrollBar().setValue(0)
                assert w.grab().save(str(destino/f"analise-detalhes-{tema}.png"))
                w.analise_detalhes.click();app.processEvents()
                w.go("sistema");app.processEvents();assert w.grab().save(str(destino/f"sistema-{tema}.png"))
            if tamanho==(850,600):
                w.go("sobre");app.processEvents();assert w.grab().save(str(destino/f"sobre-compacto-{tema}.png"))
        # Estressa a fonte de fallback sem mudar a paleta ou os estilos de produção.
        w.setStyleSheet(folha(tema).replace("13px","20px").replace("12px","19px"))
        for tamanho in ((1280,720),(1024,650),(850,600)):
            w.resize(*tamanho)
            for chave,_,_ in PAGINAS:
                w.go(chave);app.processEvents()
                pagina=w.stack.currentWidget()
                if (w.width(),w.height())!=tamanho:
                    falhas_layout.append((tema,chave,tamanho,"fonte ampliada/janela",w.size()))
                assert isinstance(pagina,QScrollArea)==(chave=="inicio")
                areas=([pagina] if isinstance(pagina,QScrollArea) else
                       [a for a in pagina.findChildren(QScrollArea,"conteudoModerno") if a.isVisible()])
                for area in areas:
                    if area.horizontalScrollBar().maximum():
                        falhas_layout.append((tema,chave,tamanho,"fonte ampliada/rolagem",area.horizontalScrollBar().maximum(),limites(area)))
        w.setStyleSheet("")
    assert not falhas_layout, falhas_layout
    w.close()
    w2=Window(False)
    assert w2.analise_resultado==dados
    consulta.assert_not_called()
    w2.close()
    cache.write_text('{"schema":1}',encoding="utf8");assert ar.ler_cache(cache) is None
print("Painel: 80 ações, 14 páginas, 7 consultas, cache, favoritos, telemetria e responsividade aprovados.")
