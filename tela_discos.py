"""Gerenciador de discos: mapa compacto, seleção única e ações contextuais."""
from PySide6.QtCore import Qt,QRectF
from PySide6.QtGui import QColor,QPainter
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QWidget,QScrollArea,QButtonGroup,QInputDialog,QFileDialog,QPlainTextEdit
from componentes import painel,box,label,button,IconeLabel,Job,barra_progresso
from consultas_windows import mapa_discos,segmentos_disco,formatar
from disco_operacoes import proteger,executar,limites,editar_volume,criar_particao,BARRAMENTOS
from visual import confirmar
from sistema import launch

DADOS="{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}"
CRITICOS=("{C12A7328-F81F-11D2-BA4B-00A0C93EC93B}","{DE94BBA4-06D1-4D40-A16A-BFD50179D6AC}")

def tamanho(n):
    """Apresentação consistente em unidades binárias."""
    return formatar("Size",n)

def nome_particao(p):
    """Nome curto da partição, sem inventar letra ou tipo."""
    letra=p.get("DriveLetter")
    return (letra+": "+str(p.get("FileSystemLabel") or p.get("FileSystem") or "Volume")) if letra else formatar("Type",p.get("Type"))

def ocupacao(p):
    """Somente o espaço lógico informado; metadados e intervalos não são livres."""
    total,livre=p.get("VolumeSize"),p.get("SizeRemaining")
    if type(total) is int and type(livre) is int and 0<=livre<=total and total>0:return (total-livre,livre,total)
    return None

def disco_dados(d):
    """A interface já bloqueia discos não elegíveis; o executor revalida no Windows."""
    return (d.get("BusType") in BARRAMENTOS and d.get("PartitionStyle")=="GPT" and bool(d.get("UniqueId"))
            and all(d.get(k) is False for k in ("IsBoot","IsSystem","IsOffline","IsReadOnly"))
            and not any(p.get("IsBoot") is not False or p.get("IsSystem") is not False or str(p.get("GptType")).upper() in CRITICOS for p in d.get("Partitions",[])))

def particao_dados(d,p):
    """Protege partições especiais, ocultas, sem volume ou sem identidade."""
    return (disco_dados(d) and p.get("FileSystem")=="NTFS" and p.get("VolumePath")
            and str(p.get("GptType")).upper()==DADOS and all(p.get(k) is False for k in ("IsReadOnly","IsHidden","IsOffline")))

class MapaFino(QWidget):
    """Barra de geometria real com ocupação quando identificada."""
    def __init__(self,d,selecionar):
        super().__init__();self.d=d;self.selecionar=selecionar;self.total=d["Size"];self.segmentos=segmentos_disco(d);self.setFixedHeight(12)
        self.setToolTip("Representação proporcional. Partições pequenas também podem ser selecionadas pelos cartões.")
    def paintEvent(self,e):
        painter=QPainter(self)
        for inicio,n,p in self.segmentos:
            x=self.width()*inicio/self.total;w=self.width()*n/self.total
            cor="#64748b" if p is None else "#8d77b6" if not p.get("DriveLetter") or p.get("IsBoot") or p.get("IsSystem") else "#486076"
            painter.fillRect(QRectF(x,0,w,self.height()),QColor(cor))
            oc=ocupacao(p) if p else None
            if oc and cor!="#8d77b6":painter.fillRect(QRectF(x,0,w*oc[0]/oc[2],self.height()),QColor("#4188c9"))
        painter.end()
    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton or self.width()<=0:return
        pos=e.position().x()*self.total/self.width()
        for inicio,n,p in self.segmentos:
            if inicio<=pos<inicio+n:
                self.selecionar(self.d,p);return

class TelaDiscos(QDialog):
    """Consulta automática sem alteração; a seleção define o único alvo da ação."""
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Gerenciar discos");self.resize(960,550)
        self.first=True;self.job=None;self.dados=[];self.alvo=None;self.botoes={};self.modo=""
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Gerenciar discos","Discos físicos e partições • selecione para consultar ou alterar.","disk")
        self.status=label("Consultando discos…","sub");l.addWidget(self.status)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.content=QWidget();self.content.setObjectName("scrollBody");self.cards=QVBoxLayout(self.content);self.cards.setContentsMargins(0,0,0,0);self.cards.setSpacing(8);self.scroll.setWidget(self.content);l.addWidget(self.scroll,1)
        self.group=QButtonGroup(self);self.group.setExclusive(True)
        self.nota=label("Selecione uma partição ou espaço não alocado.","sub");self.nota.setWordWrap(True);l.addWidget(self.nota)
        self.acoes=QHBoxLayout();l.addLayout(self.acoes)
        for k,txt,fn in (("criar","Criar partição",self.criar),("redimensionar","Redimensionar",lambda:self.alterar("redimensionar")),("formatar","Formatar",lambda:self.alterar("formatar")),("excluir","Excluir",lambda:self.alterar("excluir")),("nome","Renomear",lambda:self.editar("nome")),("letra","Alterar letra",lambda:self.editar("letra"))):
            b=button(txt,fn,style="danger" if k in ("formatar","excluir") else "");self.acoes.addWidget(b);self.botoes[k]=b
        self.detalhes_btn=button("Ver detalhes",self.detalhes);self.acoes.addWidget(self.detalhes_btn);self.acoes.addStretch()
        self.progresso=barra_progresso(8,True,False);self.progresso.hide();l.addWidget(self.progresso)
        row=QHBoxLayout();l.addLayout(row);self.refresh=button("Atualizar",self.recarregar,"refresh");row.addWidget(self.refresh);row.addStretch()
        self.native=button("Abrir no Windows",lambda:launch("diskmgmt.msc"));row.addWidget(self.native);self.fechar=button("Fechar",self.reject);row.addWidget(self.fechar);self.estado()
    def showEvent(self,e):
        super().showEvent(e)
        if self.first:self.first=False;self.recarregar()
    def recarregar(self):
        """Recolhe a geometria e identidade em uma única consulta."""
        self.iniciar(mapa_discos,"consulta")
    def iniciar(self,fn,modo):
        if self.job:return
        self.modo=modo;self.job=Job(fn,self);self.job.result.connect(self.receber);self.job.finished.connect(self.fim);self.progresso.show();self.status.setText("Em andamento…");self.estado();self.job.start()
    def receber(self,r):
        """Um comando bem-sucedido é seguido de inventário novo; falha invalida seleção."""
        if self.modo=="limites" and not isinstance(r,Exception):
            self.limites=r;return
        if self.modo=="alteracao" and not isinstance(r,Exception):
            self.reconsultar=True;self.status.setText("Operação concluída. Atualizando…");return
        if isinstance(r,Exception):
            self.render([]);self.status.setText("Não concluído: "+str(r)[:300]);return
        self.render(r)
    def render(self,discos):
        """Cria cartões de largura total; detalhes técnicos ficam no tooltip."""
        self.alvo=None;self.dados=discos
        for b in self.group.buttons():self.group.removeButton(b)
        while self.cards.count():
            item=self.cards.takeAt(0)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        self.seletores=[]
        for d in discos:
            c=box(self.cards);c.setContentsMargins(10,8,10,8);c.setSpacing(5)
            h=QHBoxLayout();h.addWidget(IconeLabel("disk",22));h.addWidget(label(f"Disco {d.get('Number','?')} — {d.get('Name') or 'Sem nome'}","section"),1)
            h.addWidget(label(f"{d.get('BusType') or '—'} · {d.get('PartitionStyle') or '—'} · {tamanho(d.get('Size'))}","sub"));c.addLayout(h)
            try:c.addWidget(MapaFino(d,self.selecionar))
            except ValueError:c.addWidget(label("Geometria indisponível","warning"))
            # Chips compactos e selecionáveis, em linhas de até quatro.
            itens=list(d.get("Partitions") or [])
            if type(d.get("LargestFreeExtent")) is int and d["LargestFreeExtent"]>=2**20:itens.append(None)
            for i in range(0,len(itens),4):
                row=QHBoxLayout();row.setSpacing(5);c.addLayout(row)
                for p in itens[i:i+4]:
                    txt=nome_particao(p)+" · "+tamanho(p.get("Size")) if p else "Não alocado · "+tamanho(d["LargestFreeExtent"])
                    b=button(txt,lambda a=d,b=p:self.selecionar(a,b),style="filter");b.setCheckable(True);self.group.addButton(b);row.addWidget(b,1);self.seletores.append((d,p,b))
                    if p:
                        oc=ocupacao(p);b.setToolTip(txt+("\nOcupado: "+tamanho(oc[0])+" | Livre: "+tamanho(oc[1]) if oc else "\nOcupação indisponível"))
                for _ in range(4-len(itens[i:i+4])):row.addStretch(1)
        self.cards.addStretch();self.status.setText(("Operação concluída · " if getattr(self,"confirmou_alteracao",False) else "")+f"{len(discos)} disco(s) · Azul: ocupado | cinza-azul: livre | roxo: sistema | cinza: intervalo")
        self.confirmou_alteracao=False;self.estado()
    def selecionar(self,d,p):
        """A barra e os chips usam a mesma identidade, sem seleção ambígua."""
        if self.job:return
        if p is None and not d.get("LargestFreeExtent"):return
        self.alvo=(d,p)
        for a,q,b in self.seletores:
            if a is d and q is p:b.setChecked(True);break
        self.estado()
    def estado(self):
        """Exibe apenas ações admissíveis e os dados essenciais do alvo."""
        livre=not self.job and not getattr(self.parent(),"busy",False)
        self.content.setEnabled(not self.job);self.refresh.setEnabled(not self.job);self.fechar.setEnabled(not self.job);self.native.setEnabled(livre)
        for b in self.botoes.values():b.hide();b.setEnabled(False)
        self.detalhes_btn.setVisible(self.alvo is not None);self.detalhes_btn.setEnabled(not self.job)
        if self.alvo is None:self.nota.setText("Selecione uma partição ou espaço não alocado.");return
        d,p=self.alvo
        if p is None:
            pode=disco_dados(d) and type(d.get("LargestFreeExtent")) is int and d["LargestFreeExtent"]>=2**20
            self.nota.setText(f"Disco {d['Number']} · Maior espaço não alocado: {tamanho(d.get('LargestFreeExtent'))}"+("" if pode else " · Somente leitura"))
            if pode:self.botoes["criar"].show();self.botoes["criar"].setEnabled(livre)
            return
        pode=particao_dados(d,p)
        if pode:
            try:proteger(p,False)
            except ValueError:pode=False
        oc=ocupacao(p)
        self.nota.setText(f"Disco {d['Number']} · {nome_particao(p)} · {tamanho(p.get('Size'))}"+(" · Ocupado "+tamanho(oc[0])+" · Livre "+tamanho(oc[1]) if oc else "")+("" if pode else " · Protegida ou não elegível"))
        if pode:
            for k,b in self.botoes.items():
                if k!="criar":b.show();b.setEnabled(livre)
    def detalhes(self):
        """Detalhes e exportação do inventário, preservados sem mais botões principais."""
        if not self.alvo or self.job:return
        import csv
        d,p=self.alvo
        dlg=QDialog(self);dlg.setWindowTitle("Detalhes do disco");dlg.resize(600,410);l=QVBoxLayout(dlg)
        painel(l,f"Disco {d['Number']} — {d.get('Name') or 'Sem nome'}","Detalhes da seleção","disk")
        campos=(("Nome",nome_particao(p)),("Capacidade",tamanho(p.get("Size"))),("Formato",p.get("FileSystem")),("Offset",tamanho(p.get("Offset"))),("Tipo",formatar("Type",p.get("Type")))) if p else (("Capacidade",tamanho(d.get("Size"))),("Maior espaço não alocado",tamanho(d.get("LargestFreeExtent"))),("Barramento",d.get("BusType")),("Estilo",d.get("PartitionStyle")))
        edit=QPlainTextEdit("\n".join(f"{k}: {v}" for k,v in campos));edit.setReadOnly(True);l.addWidget(edit)
        def exportar():
            path,_=QFileDialog.getSaveFileName(dlg,"Exportar partições","particoes.csv","CSV (*.csv)")
            if not path:return
            try:
                with open(path,"w",encoding="utf-8-sig",newline="") as f:
                    writer=csv.writer(f,delimiter=";");writer.writerow(("Disco","Partição","Letra","Nome","Capacidade","Livre"))
                    for disco in self.dados:
                        for part in disco.get("Partitions",[]):
                            valores=(disco.get("Number"),part.get("PartitionNumber"),part.get("DriveLetter"),part.get("FileSystemLabel"),part.get("Size"),part.get("SizeRemaining"))
                            writer.writerow([("'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v) for v in valores])
            except OSError as e:edit.appendPlainText(str(e))
        row=QHBoxLayout();l.addLayout(row);row.addWidget(button("Exportar CSV",exportar));row.addStretch();row.addWidget(button("Fechar",dlg.reject));dlg.exec()
    def alvo_valido(self,particao=True):
        """Revalida o alvo da interface antes de solicitar confirmação."""
        if self.job or getattr(self.parent(),"busy",False) or self.alvo is None:return None
        d,p=self.alvo
        if particao:
            if not p or not particao_dados(d,p):return None
            try:proteger(p,False)
            except ValueError:return None
        elif p is not None or not disco_dados(d):return None
        return dict(d),dict(p) if p else None
    def alterar(self,acao):
        alvo=self.alvo_valido()
        if not alvo:return
        d,p=alvo
        if acao=="redimensionar":
            self.pendente=p;self.iniciar(lambda:limites(p,False),"limites");return
        titulo="Formatar" if acao=="formatar" else "Excluir"
        if confirmar(self,f"Disco {d['Number']} — {d.get('Name')}\n{nome_particao(p)} · {tamanho(p['Size'])}\nTodos os dados desta partição serão perdidos. Confirme o backup.",titulo):
            self.iniciar(lambda:executar(p,acao,somente_virtual=False),"alteracao")
    def editar(self,acao):
        alvo=self.alvo_valido()
        if not alvo:return
        d,p=alvo;txt,ok=QInputDialog.getText(self,"Alterar volume",self.nota.text()+"\n"+("Novo nome" if acao=="nome" else "Nova letra (D–Z)"))
        if acao=="letra":txt=txt.strip().upper().rstrip(":")
        if ok and txt and confirmar(self,self.nota.text()+"\nNovo valor: "+txt+"\nAlterar letra pode interromper aplicativos.","Aplicar"):
            self.iniciar(lambda:editar_volume(p,acao,txt),"alteracao")
    def criar(self):
        alvo=self.alvo_valido(False)
        if not alvo:return
        d,_=alvo;maximo=min(2147483647,int(d.get("LargestFreeExtent") or 0)//2**20)
        if maximo<1:return
        n,ok=QInputDialog.getInt(self,"Criar partição",f"Disco {d['Number']} — tamanho em MiB",maximo,1,maximo)
        if ok and confirmar(self,f"Disco {d['Number']} — {d.get('Name')}\nCriar e formatar {n} MiB em NTFS em espaço não alocado?","Criar"):
            self.iniciar(lambda:criar_particao(d,n*2**20,False),"alteracao")
    def fim(self):
        """Finaliza fora do worker; redimensionamento usa os limites reconsultados."""
        self.job.deleteLater();self.job=None;self.progresso.hide();self.estado()
        if getattr(self,"reconsultar",False):
            self.reconsultar=False;self.confirmou_alteracao=True;self.recarregar();return
        if hasattr(self,"limites"):
            r=self.limites;del self.limites;p=self.pendente
            if not isinstance(r,dict) or any(type(r.get(k)) is not int for k in ("SizeMin","SizeMax")):self.status.setText("Limites indisponíveis.");return
            minimo=(r["SizeMin"]+2**20-1)//2**20;maximo=min(2147483647,r["SizeMax"]//2**20)
            if minimo>maximo:return
            n,ok=QInputDialog.getInt(self,"Redimensionar",nome_particao(p)+" · tamanho final em MiB",min(maximo,max(minimo,p["Size"]//2**20)),minimo,maximo)
            if ok and confirmar(self,f"Disco {p['DiskNumber']} · {nome_particao(p)}\nNovo tamanho: {n} MiB. Faça backup antes de redimensionar.","Redimensionar"):
                self.iniciar(lambda:executar(p,"redimensionar",n*2**20,False),"alteracao")
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:super().closeEvent(e)
