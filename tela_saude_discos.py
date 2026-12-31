"""Saúde e capacidade em abas independentes, com trabalho fora da interface."""
from threading import Event
import time
from PySide6.QtCore import Signal,Qt,QRectF
from PySide6.QtGui import QColor,QPainter
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QWidget,QScrollArea,QTabWidget,QComboBox,QFileDialog,QPlainTextEdit
from componentes import painel,box,label,button,Job,IconeLabel,barra_progresso
from consultas_windows import mapa_discos,formatar
from capacidade_disco import inventario,revalidar,verificar,BLOCO
from capacidade_rapida import GRAVADO,VALIDADO,FALHA,RESTAURACAO_FALHOU
from capacidade_flash import politica,prevalidar_flash,executar_flash

def diagnostico(exe=None):
    """Une fontes somente pelo serial exato; dados sem associação ficam separados."""
    from sistema import dados_discos,disk_cards
    from smart import consultar
    nativos=dados_discos();cards=disk_cards(nativos)
    if not exe:return cards
    extras=consultar(exe,identificar=True)
    for nome,campos,serial in extras:
        ch=str(serial or "").strip().casefold()
        idx=[i for i,d in enumerate(nativos) if ch and str(d.get("SerialNumber") or "").strip().casefold()==ch]
        if len(idx)!=1 or sum(str(s or "").strip().casefold()==ch for _,_,s in extras)!=1:
            cards.append((nome+" (sem associação)",campos));continue
        info=cards[idx[0]][1]
        for k,v in campos.items():
            if k not in info or info[k]=="Não informado":info[k]=v
        if info.get("Desgaste informado","Não informado")=="Não informado" and campos.get("Desgaste NVMe") not in (None,"Não informado"):
            info["Desgaste informado"]=campos["Desgaste NVMe"]
        info["Fonte"]+=" + SMART"
        if campos.get("Saúde SMART")=="ATENÇÃO — falha SMART":info["Saúde informada pelo Windows"]="Atenção (falha SMART)"
    return cards

class Blocos(QWidget):
    """Exibe grupos proporcionais de blocos lógicos do teste, não setores físicos."""
    def __init__(self):
        super().__init__();self.setFixedHeight(92);self.set(0,0,0,None)
    def set(self,g,v,t,e):
        self.g,self.v,self.t,self.e=g,v,t,e;self.amostras=None;self.update()
    def set_rapido(self,estados):
        self.amostras=tuple(estados);self.update()
    def paintEvent(self,event):
        p=QPainter(self);cols=32;rows=5;w=self.width()/cols;h=self.height()/rows
        for i in range(cols*rows):
            inicio=i*self.t//(cols*rows);fim=(i+1)*self.t//(cols*rows)
            if self.amostras is not None:
                grupo=self.amostras[i*len(self.amostras)//(cols*rows):(i+1)*len(self.amostras)//(cols*rows)]
                if any(x in (FALHA,RESTAURACAO_FALHOU) for x in grupo):cor="#d95b61"
                elif grupo and all(x==VALIDADO for x in grupo):cor="#239a72"
                elif any(x in (GRAVADO,VALIDADO) for x in grupo):cor="#4188c9"
                else:cor="#384b60"
            elif fim<=inicio:cor="#384b60"
            elif self.e is not None and inicio<=self.e<fim:cor="#d95b61"
            elif fim<=self.v:cor="#239a72"
            elif fim<=self.g:cor="#4188c9"
            else:cor="#384b60"
            p.fillRect(QRectF((i%cols)*w,(i//cols)*h,max(1,w-2),h-3),QColor(cor))
        p.end()

class TelaSaudeDiscos(QDialog):
    """Dois diagnósticos explícitos, sem autoexecutar SMART externo ou gravação."""
    andamento=Signal(str,int,int,int,object)
    andamento_rapido=Signal(str,int,int,object)
    andamento_flash=Signal(str,object,object,object)
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Saúde e autenticidade dos discos");self.resize(960,550)
        self.first=True;self.job=None;self.dados=[];self.alvos=[];self.cancelar=Event();self.modo="";self.preflight=None;self.preflight_result=None;self.autorizacao=None;self.inicio=0
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Saúde e autenticidade dos discos","Diagnóstico de armazenamento","disk")
        self.tabs=QTabWidget();l.addWidget(self.tabs,1)
        page=QWidget();pg=QVBoxLayout(page);self.tabs.addTab(page,"Saúde dos discos")
        self.nota=label("Consulte o estado informado pelo controlador.","sub");pg.addWidget(self.nota)
        scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();content.setObjectName("scrollBody");self.cards=QVBoxLayout(content);self.cards.setContentsMargins(0,0,0,0);scroll.setWidget(content);pg.addWidget(scroll,1)
        self.refresh=button("Verificar saúde",self.consultar_smart,"refresh","blue");pg.addWidget(self.refresh,alignment=Qt.AlignRight)
        page=QWidget();pg=QVBoxLayout(page);self.tabs.addTab(page,"Autenticidade e capacidade")
        c=box(pg);cab=QHBoxLayout();cab.addWidget(label("Unidade selecionada","section"),1);cab.addWidget(label("Modo de verificação","section"));c.addLayout(cab)
        row=QHBoxLayout();self.combo=QComboBox();row.addWidget(self.combo,1)
        self.tipo_teste=QComboBox();self.tipo_teste.addItem("Completa",False);self.tipo_teste.addItem("Rápida por amostragem",True);row.addWidget(self.tipo_teste);c.addLayout(row)
        self.aviso_padrao="Teste de gravação e releitura em mídia USB/SD vazia. Faça backup: uma mídia falsa pode corromper dados. Não confirma a marca."
        self.aviso=label(self.aviso_padrao,"sub");self.aviso.setWordWrap(True);c.addWidget(self.aviso)
        c=box(pg);c.addWidget(label("Mapa de verificação de blocos","section"));self.mapa=Blocos();c.addWidget(self.mapa)
        c.addWidget(label("Verde: verificado/amostrado · Azul: gravado · Vermelho: falha · Cinza: não testado","sub"))
        self.barra=barra_progresso(16,texto=False);self.barra.setRange(0,1000);self.barra.setValue(0);c.addWidget(self.barra)
        self.etapa=label("Aguardando seleção.","sub");self.etapa.setWordWrap(True);c.addWidget(self.etapa);pg.addStretch()
        row=QHBoxLayout();pg.addLayout(row);self.atualizar=button("Atualizar unidades",self.listar,"refresh");row.addWidget(self.atualizar);row.addStretch()
        self.parar=button("Cancelar teste",self.solicitar_cancelamento);self.parar.hide();row.addWidget(self.parar)
        self.testar=button("Verificar autenticidade e capacidade",self.iniciar_capacidade,"shield","blue");row.addWidget(self.testar);self.testar.setAutoDefault(False);self.testar.setDefault(False)
        self.progresso=barra_progresso(8,True,False);self.progresso.hide();l.addWidget(self.progresso)
        self.tabs.currentChanged.connect(self.aba);self.combo.currentIndexChanged.connect(self.selecao);self.andamento.connect(self.atualizar_progresso);self.andamento_rapido.connect(self.atualizar_rapido);self.tipo_teste.currentIndexChanged.connect(self.selecao);self.andamento_flash.connect(self.atualizar_flash)
        self.carregado=False;self.estado()
    def showEvent(self,e):
        super().showEvent(e)
        if self.first:self.first=False;self.executar("saude",diagnostico)
    def aba(self,i):
        """A segunda aba apenas consulta mídia elegível, nunca inicia gravação."""
        if i==1 and not self.carregado and not self.job:self.listar()
    def consultar_smart(self):
        """Uma ação de saúde; somente executável opcional explicitamente autorizado."""
        if self.job:return
        from ferramentas import localizar,obter
        exe=None
        if localizar("smart"):
            exe=obter(self,"smart",confirmar_execucao=True)
            if not exe:return
        self.executar("saude",lambda:diagnostico(exe))
    def listar(self):
        self.executar("lista",lambda:inventario(mapa_discos()))
    def executar(self,modo,fn):
        """Roteia resultado pelo tipo de tarefa, mantendo interface responsiva."""
        if self.job or self.autorizacao is not None:return
        self.modo=modo;self.job=Job(fn,self);self.job.result.connect(self.receber_job);self.job.finished.connect(self.fim)
        self.progresso.setVisible(modo not in ("teste","teste_rapido","flash"));self.estado();self.job.start()
    def receber_job(self,r):
        if self.modo=="saude":self.receber(0,r)
        elif self.modo=="lista":
            self.carregado=True;self.alvos=[] if isinstance(r,Exception) else r;self.combo.clear()
            for nome,p,motivo in self.alvos:
                self.combo.addItem(nome+(" · protegido" if motivo else " · VHD de teste" if p and p.get("VhdTeste") else ""),p)
                self.combo.setItemData(self.combo.count()-1,motivo,Qt.ToolTipRole)
            self.etapa.setText("Selecione a unidade para consultar sua elegibilidade." if self.alvos else "Nenhuma unidade encontrada.")
            if isinstance(r,Exception):self.etapa.setText("Consulta indisponível.")
        elif self.modo=="preflight":
            if isinstance(r,Exception):
                self.etapa.setText("Teste não iniciado: "+str(r)[:250]);self.preflight=None
            elif self.preflight is not None:self.preflight_result=r
        elif self.modo=="flash":
            if isinstance(r,Exception):
                self.etapa.setText("Teste interrompido: "+str(r)[:400]);return
            if r["status"]=="ok":self.barra.setValue(1000)
            if r.get("mapa"):self.mapa.set_rapido(r["mapa"])
            estados={"ok":"Espaço testado íntegro","info":"Resultado inconclusivo","fake":"Capacidade incompatível","defective":"Dados perdidos ou corrompidos","read-only":"Gravação não retida","unreliable":"Mídia instável","cancelled":"Teste cancelado","refused":"Teste recusado","error":"Falha do teste"}
            if r["estados"] and r["status"]=="ok":estados["ok"]="Amostras íntegras; capacidade total não certificada"
            self.etapa.setText(f"{estados.get(r['status'],'Resultado inconclusivo')} · {formatar('Size',r['verificados'])} verificados de {formatar('Size',r['cobertura'])}. "+r["mensagem"])
        elif self.modo=="teste_rapido":
            if isinstance(r,Exception):self.etapa.setText("Teste rápido não iniciado/concluído: "+str(r)[:250]);return
            self.mapa.set_rapido(r["estados"])
            if r["erros_restauracao"]:estado="ATENÇÃO: restauração não confirmada; não use a mídia antes de verificar/formatar"
            elif r["falha"]:estado="Falha na amostragem ("+r["falha"]+")"
            elif r["cancelado"]:estado="Amostragem cancelada"
            elif r["verificados"]==r["amostras"]:estado="Amostras íntegras; capacidade total não certificada"
            else:estado="Amostragem inconclusiva"
            self.etapa.setText(f"{estado} · {r['verificados']}/{r['amostras']} regiões verificadas · {formatar('Size',r['verificados']*r['bloco'])} amostrados. "+r.get("detalhe",""))
        else:
            if isinstance(r,Exception):self.etapa.setText("Teste não iniciado/concluído: "+str(r)[:250]);return
            v=r["verificados"];t=r["total"]
            if r["erro"] is not None:estado="Falha de leitura/gravação ou capacidade incompatível"
            elif r["cancelado"]:estado="Teste cancelado"
            elif v==t:estado="Espaço testado íntegro"
            else:estado="Teste inconclusivo"
            self.etapa.setText(f"{estado} · {formatar('Size',v*BLOCO)} verificados de {formatar('Size',r['livre'])} livres · {formatar('Size',r['gravados']*BLOCO)} gravados. "+r.get("detalhe",""))
    def receber(self,aba,r):
        """Cartões enxutos; relatório completo permanece sob demanda."""
        while self.cards.count():
            i=self.cards.takeAt(0)
            if i.widget():i.widget().hide();i.widget().deleteLater()
        self.dados=[] if isinstance(r,Exception) else r
        if isinstance(r,Exception):self.nota.setText("Consulta indisponível: "+str(r)[:200]);return
        self.nota.setText(f"{len(r)} disco(s) consultado(s)." if r else "Nenhum disco informou dados de saúde.")
        for nome,campos in r:
            c=box(self.cards);c.setContentsMargins(10,8,10,8);c.setSpacing(4)
            row=QHBoxLayout();row.addWidget(IconeLabel("disk",22));row.addWidget(label(nome,"section"),1);row.addWidget(label(campos.get("Tipo",campos.get("Interface",""))+" · "+campos.get("Capacidade","Não informado"),"sub"));c.addLayout(row)
            row=QHBoxLayout();c.addLayout(row)
            saude=campos.get("Saúde informada pelo Windows",campos.get("Saúde SMART","Não informado"))
            for titulo,valor,estilo in (("Saúde",saude,"success" if saude in ("Saudável","Aprovado") else "warning" if "falha" in saude.lower() or "atenção" in saude.lower() else "sub"),("Temperatura",campos.get("Temperatura","Não informado"),"section"),("Desgaste",campos.get("Desgaste informado",campos.get("Desgaste NVMe","Não informado")),"section")):
                col=QVBoxLayout();col.setSpacing(2);col.addWidget(label(titulo,"sub"));col.addWidget(label(valor,estilo));row.addLayout(col,1)
            row.addWidget(button("Ver detalhes",lambda n=nome,d=campos:self.detalhes(n,d)))
        self.cards.addStretch()
    def detalhes(self,nome,campos):
        """Preserva exportação e SMART opcional sem poluir a tela principal."""
        from relatorios_visuais import dialogo,tabela_campos
        dlg,l=dialogo(self,nome,"Informações técnicas informadas pelo dispositivo","disk",720,500)
        texto="\n".join(f"{k}: {v}" for k,v in campos.items())
        l.addWidget(tabela_campos(campos.items()),1)
        aviso=label("","sub");aviso.setWordWrap(True);l.addWidget(aviso);aviso.hide()
        def exportar():
            path,_=QFileDialog.getSaveFileName(dlg,"Exportar relatório","saude-discos.txt","Texto (*.txt)")
            if path:
                try:
                    with open(path,"w",encoding="utf8") as f:f.write(nome+"\n"+texto)
                except OSError as e:aviso.setText(str(e));aviso.show()
        def opcional():
            from ferramentas import obter
            exe=obter(dlg,"smart",confirmar_execucao=True)
            if exe:dlg.accept();self.executar("saude",lambda:diagnostico(exe))
        row=QHBoxLayout();l.addLayout(row);row.addWidget(button("Exportar TXT",exportar));row.addWidget(button("SMART opcional",opcional));row.addStretch();row.addWidget(button("Fechar",dlg.reject));dlg.exec()
    def iniciar_capacidade(self):
        """A autorização identifica a mídia e o risco antes de qualquer gravação."""
        if self.autorizacao is not None:
            self.autorizar();return
        p=self.combo.currentData()
        if not p or self.job or getattr(self.parent(),"busy",False):return
        rapido=bool(self.tipo_teste.currentData())
        if rapido and self.motivo_rapido(p):return
        self.preflight=(dict(p),rapido);self.preflight_result=None
        self.etapa.setText("Verificando se a mídia está vazia e pode ser testada…")
        self.executar("preflight",lambda:revalidar(dict(p)) if p.get("VhdTeste") and not rapido else prevalidar_flash(dict(p),rapido))
    def preparar_autorizacao(self,p,rapido,limpar):
        """Confirmação na própria janela, sem iniciar gravação."""
        if self.job or getattr(self.parent(),"busy",False):return
        if rapido and self.motivo_rapido(p):return
        aviso=("Teste rápido: aloca arquivos temporários e verifica amostras; não certifica toda a capacidade." if rapido else "Teste completo: grava arquivos temporários e pode demorar horas.")
        if p.get("VhdTeste"):aviso+=" VHD de diagnóstico: o pendrive anfitrião pode ficar sem espaço."
        if limpar:aviso+=" Resíduos identificados do FlashTester serão removidos; nenhum outro arquivo será removido."
        self.autorizacao=(dict(p),rapido,limpar)
        self.aviso.setText(f"{p['DriveLetter']}: — {p.get('Model')} · Use apenas mídia vazia, com backup. Mídia falsa pode corromper dados. Não desconecte. "+aviso)
        self.etapa.setText("Revise o aviso e clique em Iniciar teste para autorizar a gravação.")
        self.estado()
    def descartar_autorizacao(self):
        self.autorizacao=None;self.aviso.setText(self.aviso_padrao)
    def autorizar(self):
        """A segunda ação explícita autoriza somente a mídia e o modo revisados."""
        if self.autorizacao is None or self.job or getattr(self.parent(),"busy",False):return
        p,rapido,limpar=self.autorizacao
        self.descartar_autorizacao()
        if self.combo.currentData()!=p or bool(self.tipo_teste.currentData())!=rapido or (rapido and self.motivo_rapido(p)):
            self.etapa.setText("Seleção alterada. Verifique novamente antes de iniciar.");self.estado();return
        self.cancelar.clear();self.parar.setEnabled(True);self.inicio=time.monotonic();self.barra.setValue(0);self.mapa.set(0,0,0,None);self.etapa.setText("Revalidando a mídia…")
        if p.get("VhdTeste") and not rapido:self.executar("teste",lambda:verificar(dict(p),self.cancelar,self.andamento.emit))
        else:self.executar("flash",lambda:executar_flash(dict(p),rapido,self.cancelar,self.andamento_flash.emit,limpar_autorizado=limpar))
    def solicitar_cancelamento(self):
        if self.autorizacao is not None:
            self.descartar_autorizacao();self.etapa.setText("Teste cancelado antes de iniciar.");self.estado();return
        self.cancelar.set();self.parar.setEnabled(False)
        self.etapa.setText("Cancelando… aguarde o encerramento e a limpeza dos arquivos temporários.")
    def atualizar_progresso(self,fase,g,v,t,erro):
        """Progresso real das duas fases, sem avançar artificialmente."""
        self.mapa.set(g,v,t,erro);self.barra.setValue(int(1000*(g+v)/(2*t)) if t else 0)
        self.etapa.setText(f"{fase} · {formatar('Size',g*BLOCO)} gravados · {formatar('Size',v*BLOCO)} verificados · {self.barra.value()/10:.1f}% · {int(time.monotonic()-self.inicio)} s")
    def atualizar_rapido(self,fase,done,total,estados):
        self.mapa.set_rapido(estados);self.barra.setValue(int(1000*done/total) if total else 0)
        self.etapa.setText(f"{fase} · {self.barra.value()/10:.1f}% · {int(time.monotonic()-self.inicio)} s")
    def atualizar_flash(self,fase,done,total,mapa):
        # Progress is for the current engine phase; no synthetic completion.
        if total>0 and 0<=done<=total:self.barra.setValue(int(1000*done/total))
        elif fase!="Cleaning":self.barra.setValue(0)
        trad={"Writing":"Gravando","Verifying":"Verificando","Allocating free space":"Alocando arquivos temporários","Cleaning":"Conferindo a limpeza dos arquivos temporários"}
        if mapa:self.mapa.set_rapido(mapa)
        for numero in (1,2):
            for acao,pt in (("writing","gravando"),("reading","verificando")):
                trad[f"Probe pass {numero}/2: {acao}"]=f"Amostragem {numero}/2: {pt}"
        fase_pt=trad.get(fase,fase or "Preparando")
        if self.cancelar.is_set():fase_pt="Cancelando · "+fase_pt
        self.etapa.setText(f"FlashTester · {fase_pt} · {self.barra.value()/10:.1f}% · {int(time.monotonic()-self.inicio)} s")
    def motivo_rapido(self,p):
        if not p:return ""
        try:politica(p,True)
        except ValueError as e:return str(e)
        return ""
    def selecao(self,*_):
        """Explica a seleção sem prometer que a mídia está vazia."""
        if not self.job:
            if self.autorizacao is not None:self.descartar_autorizacao()
            self.etapa.setText(self.combo.currentData(Qt.ToolTipRole) or (self.motivo_rapido(self.combo.currentData()) if self.tipo_teste.currentData() else "") or "Selecione Verificar para conferir se a mídia está vazia.")
        self.estado()
    def estado(self):
        ativo=bool(self.job);pendente=self.autorizacao is not None;ocupado=ativo or pendente
        self.refresh.setEnabled(not ocupado);self.atualizar.setEnabled(not ocupado);self.combo.setEnabled(not ocupado);self.tipo_teste.setEnabled(not ocupado)
        p=self.combo.currentData();bloqueado=bool(self.tipo_teste.currentData() and self.motivo_rapido(p))
        self.testar.setText("Iniciar teste" if pendente else "Verificar autenticidade e capacidade");self.testar.setToolTip(self.testar.text())
        self.testar.setEnabled(not ativo and p is not None and not bloqueado and not getattr(self.parent(),"busy",False))
        self.parar.setText("Cancelar" if pendente else "Cancelar teste");self.parar.setToolTip(self.parar.text())
        if pendente:self.parar.setEnabled(True)
        self.parar.setVisible(pendente or (ativo and self.modo in ("teste","teste_rapido","flash")))
        if not ativo and bloqueado:self.etapa.setText(self.motivo_rapido(p))
        self.tabs.tabBar().setEnabled(not ocupado)
        if not ativo and hasattr(self,"combo") and self.combo.count() and self.combo.currentData() is None:
            motivo=self.combo.currentData(Qt.ToolTipRole)
            if motivo:self.etapa.setText(motivo)
    def fim(self):
        self.job.deleteLater();self.job=None;self.progresso.hide();self.estado()
        if self.modo=="preflight":
            alvo,pre=self.preflight,self.preflight_result
            self.preflight=None;self.preflight_result=None
            if alvo is not None and isinstance(pre,tuple) and len(pre)>=2:
                p,rapido=alvo
                self.preparar_autorizacao(p,rapido,bool(len(pre)>2 and pre[2]))
            elif alvo is not None:self.etapa.setText("Teste não iniciado: validação sem resultado.")
        elif self.tabs.currentIndex()==1 and not self.carregado:self.listar()
    def reject(self):
        if not self.job:
            self.descartar_autorizacao();self.estado();super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:
            self.descartar_autorizacao();self.estado();super().closeEvent(e)
