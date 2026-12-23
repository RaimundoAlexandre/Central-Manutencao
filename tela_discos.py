"""Gerenciador de discos: volumes em cartões e detalhes na mesma janela."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QWidget,QScrollArea,
                              QButtonGroup,QInputDialog,QFileDialog,QTabWidget,QTableWidget,QTableWidgetItem,QHeaderView)
from componentes import painel,box,label,button,IconeLabel,Job,barra_progresso
from consultas_windows import mapa_discos,formatar
from particionamento import (MIB,disco_editavel,volume_editavel,formatavel,redimensionavel,limpar_permitido,
                             receptor,pode_estender,espaco_livre,limites_volume,dividir,unir,acao_volume,criar,limpar_disco,FORMATOS)
from visual import confirmar
from sistema import launch

def tamanho(n):
    """Unidades de armazenamento coerentes com o inventário."""
    return formatar("Size",n)

def nome_particao(p):
    """Nome legível, sem simular letras para partições reservadas."""
    letra=p.get("DriveLetter")
    return letra+": "+str(p.get("FileSystemLabel") or "Disco local") if letra else "Volume sem letra" if p.get("FileSystem") in ("RAW","NTFS","exFAT","FAT32","") and p.get("Type") in ("Basic","IFS","FAT32","FAT32 LBA") else formatar("Type",p.get("Type"))

def ocupacao(p):
    """Ocupação real do volume, não da geometria física."""
    total,livre=p.get("VolumeSize"),p.get("SizeRemaining")
    if type(total) is int and type(livre) is int and 0<=livre<=total and total>0:return total-livre,livre,total
    return None

# Compatibilidade com verificações conservadoras anteriores.
disco_dados=limpar_permitido

class TelaDiscos(QDialog):
    """Seleção única, operações contextuais e consulta em segundo plano."""
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("Gerenciar discos");self.resize(960,550)
        self.first=True;self.job=None;self.dados=[];self.alvo=None;self.botoes={};self.modo="";self.resultado=None
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Gerenciar discos","Organize o armazenamento e as partições.","disk")
        self.status=label("Consultando discos…","sub");self.status.setWordWrap(True);l.addWidget(self.status)
        self.tabs=QTabWidget();l.addWidget(self.tabs,1)
        principal=QWidget();p=QVBoxLayout(principal);p.setContentsMargins(4,8,4,4)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.content=QWidget();self.content.setObjectName("scrollBody")
        self.cards=QVBoxLayout(self.content);self.cards.setContentsMargins(0,0,0,0);self.cards.setSpacing(8)
        self.scroll.setWidget(self.content);p.addWidget(self.scroll);self.tabs.addTab(principal,"Unidades")
        detalhes=QWidget();dl=QVBoxLayout(detalhes);self.detalhe_titulo=label("Selecione um disco.","section");dl.addWidget(self.detalhe_titulo)
        self.tabela=QTableWidget(0,4);self.tabela.setHorizontalHeaderLabels(["Partição","Tipo","Capacidade","Espaço livre"]);self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.tabela.setEditTriggers(QTableWidget.NoEditTriggers);dl.addWidget(self.tabela)
        row=QHBoxLayout();dl.addLayout(row)
        for k,txt in (("nome","Renomear volume"),("letra","Alterar letra")):
            b=button(txt,lambda k=k:self.editar(k));self.botoes[k]=b;row.addWidget(b)
        row.addStretch();row.addWidget(button("Exportar CSV",self.exportar))
        self.tabs.addTab(detalhes,"Detalhes")
        self.group=QButtonGroup(self);self.group.setExclusive(True)
        self.nota=label("Selecione uma unidade.","sub");self.nota.setWordWrap(True);l.addWidget(self.nota)
        self.acoes=QHBoxLayout();l.addLayout(self.acoes)
        for k,txt,fn in (("redimensionar","Particionar",lambda:self.alterar("redimensionar")),("estender","Estender",lambda:self.alterar("estender")),("unir","Desparticionar",lambda:self.alterar("unir")),("criar","Criar partição",self.criar),("formatar","Formatar",lambda:self.alterar("formatar")),("excluir","Excluir",lambda:self.alterar("excluir"))):
            b=button(txt,fn,style="danger" if k in ("formatar","excluir","unir") else "");self.acoes.addWidget(b);self.botoes[k]=b
        self.acoes.addStretch()
        self.progresso=barra_progresso(8,True,False);self.progresso.hide();l.addWidget(self.progresso)
        row=QHBoxLayout();l.addLayout(row);self.refresh=button("Atualizar",self.recarregar,"refresh");row.addWidget(self.refresh)
        self.disco_btn=button("Limpar disco",lambda:self.acao_disco(False));row.addWidget(self.disco_btn)
        self.formatar_disco_btn=button("Formatar disco inteiro",lambda:self.acao_disco(True));row.addWidget(self.formatar_disco_btn);row.addStretch()
        self.detalhes_btn=button("Ver detalhes",self.detalhes);row.addWidget(self.detalhes_btn)
        self.native=button("Abrir no Windows",lambda:launch("diskmgmt.msc"));row.addWidget(self.native);self.fechar=button("Fechar",self.reject);row.addWidget(self.fechar)
        self.estado()
    def showEvent(self,e):
        super().showEvent(e)
        if self.first:self.first=False;self.recarregar()
    def recarregar(self):
        """Consulta sem alterar nenhum volume."""
        self.iniciar(mapa_discos,"consulta")
    def iniciar(self,fn,modo):
        """Desabilita ações enquanto o único trabalhador de disco está ativo."""
        if self.job:return
        self.modo=modo;self.resultado=None;self.job=Job(fn,self);self.job.result.connect(self.receber);self.job.finished.connect(self.fim)
        self.progresso.show();self.status.setText("Consultando limites de tamanho no Windows…" if modo=="limites" else "Em andamento…");self.estado();self.job.start()
    def receber(self,r):
        """Guarda o resultado para finalizar na thread da interface."""
        self.resultado=r
    def render(self,discos):
        """Mostra somente volumes e espaços utilizáveis na aba principal."""
        self.alvo=None;self.dados=discos
        for b in self.group.buttons():self.group.removeButton(b)
        while self.cards.count():
            item=self.cards.takeAt(0)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        self.seletores=[]
        for d in discos:
            c=box(self.cards);c.setContentsMargins(10,8,10,8);c.setSpacing(5)
            h=QHBoxLayout();h.addWidget(IconeLabel("disk",22));h.addWidget(label(f"Disco {d.get('Number','?')} — {d.get('Name') or 'Sem nome'}","section"),1)
            h.addWidget(label(f"{d.get('BusType') or '—'} · {tamanho(d.get('Size'))}","sub"));c.addLayout(h)
            itens=[p for p in d.get("Partitions",[]) if p.get("DriveLetter") or formatavel(d,p)]
            if espaco_livre(d)>=32*MIB or not itens:itens.append(None)
            for p in itens:
                linha=QHBoxLayout();c.addLayout(linha)
                txt=nome_particao(p) if p else "Não alocado" if espaco_livre(d)>=32*MIB else "Sem unidade montada"
                b=button(txt,lambda d=d,p=p:self.selecionar(d,p),style="filter");b.setCheckable(True);b.setMinimumWidth(180);self.group.addButton(b);linha.addWidget(b,2);self.seletores.append((d,p,b))
                oc=ocupacao(p) if p else None
                if oc:
                    bar=barra_progresso(7,False,False);bar.setValue(round(100*oc[0]/oc[2]));linha.addWidget(bar,3)
                    linha.addWidget(label(f"{tamanho(oc[1])} livres de {tamanho(oc[2])}","sub"),3)
                else:
                    linha.addWidget(label(tamanho(p.get("Size") if p else espaco_livre(d)),"sub"),6)
        self.cards.addStretch();self.status.setText(f"{len(discos)} disco(s) conectado(s)")
        if self.seletores:self.selecionar(*self.seletores[0][:2])
        else:self.estado()
    def selecionar(self,d,p):
        """Atualiza as ações e os detalhes do disco selecionado."""
        if self.job:return
        self.alvo=(d,p)
        for a,q,b in self.seletores:
            if a is d and q is p:b.setChecked(True);break
        self.preencher_detalhes();self.estado()
    def estado(self):
        """A interface não oferece ações destrutivas sobre o Windows."""
        livre=not self.job and not getattr(self.parent(),"busy",False)
        self.tabs.setEnabled(not self.job);self.refresh.setEnabled(not self.job);self.fechar.setEnabled(not self.job);self.native.setEnabled(livre)
        for b in self.botoes.values():b.hide();b.setEnabled(False)
        self.detalhes_btn.setEnabled(livre and self.alvo is not None);self.disco_btn.hide();self.disco_btn.setEnabled(False);self.formatar_disco_btn.hide();self.formatar_disco_btn.setEnabled(False)
        if not self.alvo:self.nota.setText("Selecione uma unidade.");return
        d,p=self.alvo;permitidas=[]
        integral=limpar_permitido(d) and bool(d.get("Path"))
        self.disco_btn.setVisible(integral and d.get("PartitionStyle")!="RAW");self.disco_btn.setEnabled(livre and integral and d.get("PartitionStyle")!="RAW")
        pode_formatar=integral or (limpar_permitido(d) and len(d.get("Partitions",[]))==1 and formatavel(d,d["Partitions"][0]) and d["Size"]-d["Partitions"][0]["Size"]<=4*MIB)
        self.formatar_disco_btn.setVisible(pode_formatar);self.formatar_disco_btn.setEnabled(livre and pode_formatar)
        if p:
            self.nota.setText(f"Disco {d['Number']} · {nome_particao(p)} · {tamanho(p.get('Size'))}")
            if redimensionavel(d,p):permitidas+=["redimensionar"]
            if pode_estender(d,p):permitidas+=["estender"]
            if formatavel(d,p):permitidas+=["formatar"]
            if volume_editavel(d,p) and p.get("IsBoot") is False:permitidas+=["excluir","nome","letra"]
            if receptor(d,p):
                permitidas+=["unir"]
                if "excluir" in permitidas:permitidas.remove("excluir")
        else:
            self.nota.setText(f"Disco {d['Number']} · Espaço não alocado: {tamanho(espaco_livre(d))}")
            if disco_editavel(d) and espaco_livre(d)>=32*MIB:permitidas+=["criar"]
        for k in permitidas:self.botoes[k].show();self.botoes[k].setEnabled(livre)
    def preencher_detalhes(self):
        """Aba interna: todas as partições, inclusive reservas somente informativas."""
        d,_=self.alvo;self.detalhe_titulo.setText(f"Disco {d['Number']} — {d.get('Name')} · {d.get('PartitionStyle')}")
        partes=d.get("Partitions",[]);self.tabela.setRowCount(len(partes))
        for i,p in enumerate(partes):
            for j,v in enumerate((nome_particao(p),p.get("FileSystem") or formatar("Type",p.get("Type")),tamanho(p.get("Size")),tamanho(p.get("SizeRemaining")))):
                self.tabela.setItem(i,j,QTableWidgetItem(str(v)))
    def detalhes(self):
        """Alterna para a aba interna, sem abrir outra janela."""
        if self.alvo and not self.job:self.tabs.setCurrentIndex(1)
    def exportar(self):
        """Exportação CSV com proteção contra fórmulas em rótulos externos."""
        import csv
        path,_=QFileDialog.getSaveFileName(self,"Exportar partições","particoes.csv","CSV (*.csv)")
        if not path:return
        try:
            with open(path,"w",encoding="utf-8-sig",newline="") as f:
                writer=csv.writer(f,delimiter=";");writer.writerow(("Disco","Partição","Letra","Nome","Capacidade","Livre"))
                for d in self.dados:
                    for p in d.get("Partitions",[]):
                        valores=(d.get("Number"),p.get("PartitionNumber"),p.get("DriveLetter"),p.get("FileSystemLabel"),p.get("Size"),p.get("SizeRemaining"))
                        writer.writerow([("'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v) for v in valores])
        except OSError as e:self.status.setText(str(e))
    def valido(self,k):
        """Recusa seleção ausente, operação incompatível ou atividade concorrente."""
        if self.job or getattr(self.parent(),"busy",False) or not self.alvo or not self.botoes[k].isEnabled():return None
        return self.alvo
    def alterar(self,acao):
        """Consulta limites antes de escolher tamanho e confirma perdas explicitamente."""
        a=self.valido(acao)
        if not a:return
        d,p=a
        if acao in ("redimensionar","estender"):
            self.pendente=(d,p,acao);self.iniciar(lambda:limites_volume(d,p,False),"limites");return
        if acao=="unir":
            q=receptor(d,p)
            if q and confirmar(self,f"Disco {d['Number']} — {d['Name']}\nExcluir {nome_particao(p)} ({tamanho(p['Size'])}) e devolver o espaço a {nome_particao(q)}?\nTodos os arquivos da unidade excluída serão perdidos. Faça backup.","Desparticionar"):
                self.iniciar(lambda:unir(d,p,q,False),"alteracao")
            return
        fs=None
        if acao=="formatar":
            fs,ok=QInputDialog.getItem(self,"Formatar unidade","Sistema de arquivos",list(FORMATOS),0,False)
            if not ok:return
        titulo="Formatar" if acao=="formatar" else "Excluir"
        if confirmar(self,f"Disco {d['Number']} — {d.get('Name')}\n{nome_particao(p)} · {tamanho(p['Size'])}"+(f" · {fs}" if fs else "")+"\nTodos os dados desta partição serão perdidos. Confirme o backup.",titulo):
            self.iniciar(lambda:acao_volume(d,p,acao,fs,False),"alteracao")
    def editar(self,acao):
        """Preserva as funções de rótulo e letra na aba de detalhes."""
        a=self.valido(acao)
        if not a:return
        d,p=a;txt,ok=QInputDialog.getText(self,"Alterar volume","Novo nome" if acao=="nome" else "Nova letra (D–Z)")
        if acao=="letra":txt=txt.strip().upper().rstrip(":")
        if ok and txt and confirmar(self,self.nota.text()+"\nNovo valor: "+txt,"Aplicar"):
            self.iniciar(lambda:acao_volume(d,p,acao,txt,False),"alteracao")
    def criar(self):
        """Cria volume no maior intervalo disponível."""
        a=self.valido("criar")
        if not a:return
        d,_=a;m=min(2147483647,espaco_livre(d)//MIB)
        if m<32:return
        n,ok=QInputDialog.getInt(self,"Criar partição","Tamanho da nova unidade (MiB)",m,32,m)
        if ok and confirmar(self,f"Disco {d['Number']} — {d['Name']}\nCriar {n} MiB em NTFS"+(" e inicializar como GPT?" if d["PartitionStyle"]=="RAW" else "?"),"Criar"):
            self.iniciar(lambda:criar(d,n*MIB,False),"alteracao")
    def acao_disco(self,formatar_tudo=False):
        """Limpar e formatar são ações distintas, sem opção destrutiva pré-selecionada."""
        botao=self.formatar_disco_btn if formatar_tudo else self.disco_btn
        if self.job or not self.alvo or not botao.isEnabled():return
        d,_=self.alvo
        if not limpar_permitido(d):return
        fs="NTFS"
        if formatar_tudo:
            fs,ok=QInputDialog.getItem(self,"Formatar disco inteiro","Sistema de arquivos",list(FORMATOS),1 if d.get("BusType") in ("USB","SD","MMC") else 0,False)
            if not ok:return
        modo="Formatar disco inteiro ("+fs+")" if formatar_tudo else "Remover todas as partições (espaço não alocado)"
        nomes=", ".join(nome_particao(p) for p in d.get("Partitions",[]))
        if confirmar(self,f"Disco {d['Number']} — {d['Name']} · {tamanho(d['Size'])}\n{nomes}\n{modo}\nTODOS os dados serão perdidos. Confirme o backup.",modo):
            self.iniciar(lambda:limpar_disco(d,formatar_tudo,False,fs),"alteracao")
    def fim(self):
        """Atualiza inventário mesmo após falha de operação composta."""
        r=self.resultado;modo=self.modo;self.job.deleteLater();self.job=None;self.progresso.hide();self.estado()
        if modo=="alteracao":
            self.mensagem=("Não concluído: "+str(r)[:350]) if isinstance(r,Exception) else "Operação concluída."
            self.recarregar();return
        if isinstance(r,Exception):
            if modo=="consulta":self.render([])
            self.status.setText("Não concluído: "+str(r)[:350]);return
        if modo=="consulta":
            self.render(r)
            if hasattr(self,"mensagem"):self.status.setText(self.mensagem);del self.mensagem
            return
        if modo!="limites":return
        d,p,acao=self.pendente
        if not isinstance(r,dict) or any(type(r.get(k)) is not int for k in ("SizeMin","SizeMax")):self.status.setText("Limites indisponíveis.");return
        if acao=="redimensionar":
            minimo=((p["Offset"]+r["SizeMin"]+MIB-1)//MIB)*MIB-p["Offset"]
            m=min(2147483647,(p["Size"]-minimo)//MIB)
            if m<32:self.status.setText("O Windows não permite reduzir esta unidade no momento.");return
            n,ok=QInputDialog.getInt(self,"Particionar",f"{nome_particao(p)} · tamanho da nova unidade (MiB)",min(m,10240),32,m)
            if ok and confirmar(self,f"Disco {d['Number']} · {nome_particao(p)}\nReduzir a unidade e criar outra de {n} MiB em NTFS. Faça backup antes de continuar.","Particionar"):
                self.iniciar(lambda:dividir(d,p,n*MIB,False),"alteracao")
        else:
            m=r["SizeMax"]-p["Size"]
            if m<MIB:self.status.setText("Não existe espaço não alocado contíguo à direita.");return
            if confirmar(self,f"{nome_particao(p)} · adicionar {tamanho(m)} de espaço contíguo. Faça backup antes de continuar.","Estender"):
                self.iniciar(lambda:acao_volume(d,p,"estender",r["SizeMax"],False),"alteracao")
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:super().closeEvent(e)
