"""Painéis de consulta visual de áudio e rede; nenhuma alteração na abertura."""
import ipaddress
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication,QDialog,QVBoxLayout,QHBoxLayout,QGridLayout,
    QScrollArea,QWidget,QComboBox,QFileDialog)
from componentes import painel,box,button,label,cartao_grade,IconeLabel,barra_progresso
from tema import estado_visual
from consulta_componentes import resumo_cards,mostrar_resumo
from consultas_windows import consultar,formatar,informacoes_rede
from desempenho import Tarefa
from sistema import launch
from visual import resultado

def texto_valor(value):
    """Formata campos ausentes e listas sem inventar valores."""
    if isinstance(value,list):return " / ".join(str(x) for x in value if x) or "Não informado"
    return "Não informado" if value is None or value=="" else str(value)

class TelaConsultaVisual(QDialog):
    """Três apresentações próprias, com consulta assíncrona e detalhes opcionais."""
    def __init__(self,parent,nome):
        super().__init__(parent);self.nome=nome;self.job=None;self.first=True;self.dados=[]
        self.setWindowTitle(nome);self.resize(890,520)
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,nome,{"Som":"Dispositivos de áudio registrados no Windows.",
            "Adaptadores de rede":"Conexões e interfaces disponíveis.",
            "Informações de rede":"Endereços e configuração das interfaces."}[nome],
            "speaker" if nome=="Som" else "network")
        if nome=="Informações de rede":
            linha=QHBoxLayout();linha.addWidget(label("Interface","sub"))
            self.interfaces=QComboBox();linha.addWidget(self.interfaces,1);l.addLayout(linha)
            self.interfaces.currentIndexChanged.connect(self.render)
        if nome in ("Adaptadores de rede","Som"):
            self.contadores=resumo_cards(l,("Dispositivos registrados","Sem erros reportados") if nome=="Som" else ("Adaptadores disponíveis","Links conectados"))
        self.sumario=label("Aguardando consulta…","sub");self.sumario.setWordWrap(True);l.addWidget(self.sumario)
        self.progresso=barra_progresso(altura=12,indeterminado=True,texto=False);self.progresso.hide();l.addWidget(self.progresso)
        scroll=QScrollArea();scroll.setWidgetResizable(True);w=QWidget();w.setObjectName("scrollBody")
        self.cards=QVBoxLayout(w);self.cards.setContentsMargins(0,0,0,0);self.cards.setSpacing(8)
        scroll.setWidget(w);l.addWidget(scroll,1)
        row=QHBoxLayout();l.addLayout(row)
        self.refresh=button("Atualizar",self.recarregar,"repair","blue");row.addWidget(self.refresh)
        self.extras=[]
        if nome=="Informações de rede":
            for title,fn in (("Copiar",self.copiar),("Exportar TXT",self.exportar),("Detalhes avançados",lambda:self.detalhes(self.atual()))):
                b=button(title,fn);row.addWidget(b);self.extras.append(b)
        else:
            row.addWidget(button("Configurações de som" if nome=="Som" else "Configurações de rede",
                lambda:self.abrir("ms-settings:sound" if nome=="Som" else "ms-settings:network-status")))
        row.addStretch();row.addWidget(button("Fechar",self.reject));self.estado()

    def estado(self):
        self.refresh.setEnabled(not self.job)
        for b in self.extras:b.setEnabled(not self.job and bool(self.dados))

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:self.first=False;self.recarregar()

    def recarregar(self):
        if self.job:return
        self.job=Tarefa(informacoes_rede if self.nome=="Informações de rede" else lambda:consultar(self.nome),self)
        self.sumario.setText("Consultando…");estado_visual(self.sumario,"info");self.progresso.show();self.estado()
        self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()

    def receber(self,dados):
        if isinstance(dados,Exception):
            self.dados=[]
            if self.nome=="Informações de rede":self.interfaces.clear()
            self.render();self.sumario.setText("Consulta indisponível: "+str(dados)[:260]);estado_visual(self.sumario,"aviso");self.estado();return
        self.dados=dados
        if self.nome=="Informações de rede":
            idx=self.interfaces.currentData();self.interfaces.blockSignals(True);self.interfaces.clear()
            for d in dados:self.interfaces.addItem(texto_valor(d.get("InterfaceAlias")),d.get("InterfaceIndex"))
            pos=self.interfaces.findData(idx) if idx is not None else -1
            if pos<0:pos=next((i for i,d in enumerate(dados) if d.get("Status")=="Up" and d.get("IPv4Gateway")),0)
            if dados:self.interfaces.setCurrentIndex(pos)
            self.interfaces.blockSignals(False)
        self.render();estado_visual(self.sumario,"neutro");self.estado()

    def fim(self):
        self.job.deleteLater();self.job=None;self.progresso.hide();self.estado()

    def limpar(self):
        while self.cards.count():
            i=self.cards.takeAt(0)
            if i.widget():
                i.widget().hide();i.widget().deleteLater()

    def render(self,*_):
        self.limpar()
        if not self.dados:
            for v in getattr(self,"contadores",[]):v.setText("—")
            self.sumario.setText("Nenhum registro disponível.");return
        if self.nome=="Informações de rede":self.render_rede();return
        som=self.nome=="Som";chave="Name";ok="OK" if som else "Up"
        ativos=sum(d.get("Status")==ok for d in self.dados)
        self.sumario.setText(f"{len(self.dados)} dispositivos • {ativos} sem erros reportados" if som
            else f"{len(self.dados)} adaptadores • {ativos} conexões ativas")
        mostrar_resumo(self.contadores,(len(self.dados),ativos))
        if not som:self.sumario.setText("Estado do link local • não indica acesso à internet.")
        else:self.sumario.setText("Estado reportado pelo Windows; não indica necessariamente a saída de áudio ativa.")
        for d in self.dados:
            c=box(self.cards)
            if som:c.setContentsMargins(12,6,12,6);c.setSpacing(4)
            row=QHBoxLayout();c.addLayout(row)
            nome=str(d.get("Name") or "").casefold()
            # Ícones são apenas categorias visuais, não uma inferência de saída ativa.
            icone=("audio-virtual" if "virtual" in nome else "headphones" if any(x in nome for x in ("usb","headset","headphone","fone")) else
                "monitor" if any(x in nome for x in ("nvidia","amd high definition","hdmi","displayport")) else "speaker") if som else "network"
            row.addWidget(IconeLabel(icone,28,"actionIcon",38))
            col=QVBoxLayout();col.setSpacing(2);n=label(texto_valor(d.get(chave)),"section");n.setWordWrap(True);col.addWidget(n)
            sub=label(texto_valor(d.get("Manufacturer" if som else "InterfaceDescription")),"sub");sub.setWordWrap(True);col.addWidget(sub);row.addLayout(col,1)
            estado=d.get("Status");texto={"Unknown":"Desconhecido","Disconnected":"Desconectado","Not Present":"Não presente"}.get(estado,formatar("Status",estado))
            row.addWidget(label("Sem erros reportados" if som and estado=="OK" else texto,"success" if estado==ok else "sub"))
            row.addWidget(button("Detalhes",lambda dado=d:self.detalhes(dado)))
            if not som:
                r=QHBoxLayout();c.addLayout(r)
                for titulo,valor in (("Velocidade do link",d.get("LinkSpeed")),("Endereço MAC",d.get("MacAddress")),("Tipo de mídia",d.get("MediaType"))):
                    v=QVBoxLayout();v.addWidget(label(titulo,"sub"));value=label(texto_valor(valor),"metric" if titulo=="Velocidade do link" else "section");value.setWordWrap(True);v.addWidget(value);r.addLayout(v,1)
        self.cards.addStretch()

    def atual(self):
        i=self.interfaces.currentIndex()
        return self.dados[i] if 0<=i<len(self.dados) else {}

    def render_rede(self):
        d=self.atual();self.sumario.setText(f"{len(self.dados)} interfaces • {formatar('Status',d.get('Status'))} (link local)")
        grid=QGridLayout();wrap=QWidget();wrap.setLayout(grid);grid.setContentsMargins(0,0,0,0);self.cards.addWidget(wrap)
        mask=[]
        for p in d.get("PrefixLength") or []:
            try:mask.append(str(ipaddress.IPv4Network(f"0.0.0.0/{int(p)}").netmask))
            except (ValueError,TypeError):continue
        campos=(("Endereço IPv4",d.get("IPv4"),"network"),("Gateway padrão",d.get("IPv4Gateway"),"network"),
            ("Máscara de sub-rede",mask,"network"),("Servidores DNS",d.get("DNS"),"network"),
            ("Adaptador",d.get("InterfaceDescription"),"network"),("Velocidade do link",d.get("LinkSpeed"),"monitor"),
            ("Endereço MAC",d.get("MacAddress"),"network"),("Configuração IPv4",d.get("Dhcp"),"repair"))
        for i,(titulo,valor,icone) in enumerate(campos):
            c=cartao_grade(grid,i,titulo,icone);v=label(texto_valor(valor),"section");v.setWordWrap(True);v.setTextInteractionFlags(Qt.TextSelectableByMouse);c.addWidget(v)
        self.cards.addStretch()

    def relatorio(self,d):
        labels={"Name":"Dispositivo","Manufacturer":"Fabricante","Status":"Estado","PNPDeviceID":"Identificador",
            "InterfaceAlias":"Interface","InterfaceDescription":"Adaptador","InterfaceIndex":"Índice",
            "IPv4":"IPv4","PrefixLength":"Prefixos IPv4","IPv4Gateway":"Gateway IPv4","IPv6":"IPv6",
            "IPv6Gateway":"Gateway IPv6","DNS":"DNS","Dhcp":"DHCP IPv4","LinkSpeed":"Velocidade",
            "MacAddress":"MAC","MediaType":"Tipo de mídia"}
        return "\n".join(f"{labels.get(k,k)}: {texto_valor(v)}" for k,v in d.items())

    def detalhes(self,d):
        resultado(self,self.nome,"Consulta","Informações avançadas",self.relatorio(d))

    def copiar(self):
        if self.dados:QApplication.clipboard().setText(self.relatorio(self.atual()));self.sumario.setText("Dados da interface copiados.")

    def exportar(self):
        if not self.dados:return
        path,_=QFileDialog.getSaveFileName(self,"Exportar informações de rede","rede.txt","Texto (*.txt)")
        if path:
            try:
                with open(path,"w",encoding="utf-8") as f:f.write("\n\n".join(self.relatorio(d) for d in self.dados))
                self.sumario.setText("Relatório exportado.")
            except OSError as e:resultado(self,self.nome,"Erro",str(e))

    def abrir(self,cmd):
        """O atalho pode alterar configurações; não abre durante manutenção concorrente."""
        parent=self.parent()
        if self.job or getattr(parent,"busy",False) or getattr(getattr(parent,"painel_otimizacoes",None),"escrita",False):
            self.sumario.setText("Aguarde a manutenção atual para alterar configurações.");return
        try:launch(cmd)
        except Exception as e:resultado(self,self.nome,"Erro",str(e))

    def reject(self):
        if not self.job:super().reject()

    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)
