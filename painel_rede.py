"""Painel de rede com diagnósticos comparáveis e velocímetro Qt independente."""
import math
import time
from threading import Event
from PySide6.QtCore import Qt,QRectF,QPointF,Signal,Property,QPropertyAnimation,QEasingCurve,QTimer
from PySide6.QtGui import QPainter,QColor,QPen,QFont
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QComboBox,QScrollArea
from componentes import box,label,button,barra_progresso
from tema import tom
from rede_motor import diagnosticar,recomenda_dns,otimizar_dns,servidores,medir

class Velocimetro(QWidget):
    """Ponteiro animado de 0 a 2500 Mbps; número não é limitado pela escala."""
    def __init__(self,parent=None):
        super().__init__(parent);self.setMinimumHeight(210);self._valor=0.;self.modo="Download"
        self.anim=QPropertyAnimation(self,b"valor",self);self.anim.setDuration(180);self.anim.setEasingCurve(QEasingCurve.OutCubic)
    def get_valor(self):return self._valor
    def set_valor(self,v):self._valor=float(v);self.update()
    valor=Property(float,get_valor,set_valor)
    def mostrar(self,modo,v):
        """Atualiza somente a grandeza medida, sem extrapolar o ponteiro."""
        if modo!=self.modo:self.anim.stop();self.set_valor(0.);self.modo=modo
        self.anim.stop();self.anim.setStartValue(self._valor);self.anim.setEndValue(float(v));self.anim.start()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width()/2,self.height()*.65)
        escala=min(self.width()/365,self.height()/220);p.scale(escala,escala)
        r=100;rect=QRectF(-r,-r,2*r,2*r)
        p.setPen(QPen(QColor(tom("trilho")),9,Qt.SolidLine,Qt.RoundCap));p.drawArc(rect,-45*16,270*16)
        p.setPen(QPen(QColor(tom("grafico")),5,Qt.SolidLine,Qt.RoundCap))
        for i in range(25):p.drawArc(rect,int((225-i*270/25)*16),-int(7*16))
        for i in range(6):
            a=math.radians(225-i*54);x=119*math.cos(a);y=-119*math.sin(a)
            p.setPen(QColor(tom("secundario")));p.setFont(QFont("Segoe UI",8))
            p.drawText(QRectF(x-25,y-8,50,16),Qt.AlignCenter,str(i*500))
        ang=math.radians(225-270*max(0,min(1,self._valor/2500)))
        p.setPen(QPen(QColor(tom("acento")),3,Qt.SolidLine,Qt.RoundCap));p.drawLine(QPointF(0,0),QPointF(82*math.cos(ang),-82*math.sin(ang)))
        p.setBrush(QColor(tom("acento")));p.setPen(Qt.NoPen);p.drawEllipse(QPointF(0,0),5,5)
        p.setPen(QColor(tom("texto")));p.setFont(QFont("Segoe UI",21,QFont.Bold))
        p.drawText(QRectF(-135,10,270,37),Qt.AlignCenter,f"{self._valor:.1f}")
        p.setFont(QFont("Segoe UI",10));p.setPen(QColor(tom("secundario")))
        p.drawText(QRectF(-135,47,270,20),Qt.AlignCenter,self.modo+" · Mbps");p.end()

class PainelRede(QWidget):
    """Identifica alterações e medições sem popups de sucesso ou dados inventados."""
    amostra=Signal(str,float,object)
    servidor_atual=Signal(str)
    def __init__(self,janela):
        super().__init__();self.janela=janela;self.ativo=False;self.atual=None;self.antes=None;self.consentiu=False
        self.stop=Event();self.baseline=None;self.inicio=0
        self.amostra.connect(self.receber_amostra);self.servidor_atual.connect(lambda s:self.status_teste.setText(s))
        l=QVBoxLayout(self);l.setContentsMargins(6,8,6,8);l.setSpacing(10)
        card=box(l);row=QHBoxLayout();card.addLayout(row)
        titulo=label("Diagnóstico de conexão","heading");titulo.setWordWrap(True);row.addWidget(titulo,1)
        self.btn_diag=janela.action("Diagnosticar rede","activity","blue");row.addWidget(self.btn_diag)
        self.btn_opt=button("Otimizar",self.otimizar,"repair");row.addWidget(self.btn_opt);self.btn_opt.setEnabled(False)
        grid=QGridLayout();card.addLayout(grid);self.valores={}
        for i,(chave,titulo) in enumerate((("interfaces","Interfaces ativas"),("rota","Rota padrão"),("dns","Resolução DNS"),("ping","Ping externo"),("perda","Perda de pacotes"),("jitter","Variação de latência"))):
            wrapper=QWidget();cl=QVBoxLayout(wrapper);cl.setContentsMargins(0,0,0,0);c=box(cl);titulo_metric=label(titulo,"sub");titulo_metric.setWordWrap(True);c.addWidget(titulo_metric);v=label("—","metric");v.setWordWrap(True);c.addWidget(v);grid.addWidget(wrapper,i//3,i%3);self.valores[chave]=v
        self.detalhe=label("Inicie para verificar a conexão. O diagnóstico não altera configurações.","sub");self.detalhe.setWordWrap(True);card.addWidget(self.detalhe)
        self.barra=barra_progresso(12,True,False);self.barra.hide();card.addWidget(self.barra)
        speed=box(l);header=QHBoxLayout();speed.addLayout(header);header.addWidget(label("Teste de velocidade","heading"),1)
        self.cancelar=button("Cancelar",self.stop.set);self.cancelar.hide();header.addWidget(self.cancelar)
        self.btn_speed=button("Iniciar teste",self.iniciar_teste,"activity","blue");header.addWidget(self.btn_speed)
        row=QHBoxLayout();speed.addLayout(row);self.combo=QComboBox();self.combo.addItem("Servidor automático",None);self.combo.setMinimumWidth(140);self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.combo.setMinimumContentsLength(14);row.addWidget(self.combo,1)
        self.btn_servidor=button("Escolher servidor",self.escolher,"network");row.addWidget(self.btn_servidor)
        self.status_teste=label("M-Lab NDT7 · nenhuma medição realizada","sub");self.status_teste.setWordWrap(True);speed.addWidget(self.status_teste)
        self.vel=Velocimetro();speed.addWidget(self.vel)
        row=QHBoxLayout();speed.addLayout(row);self.medidas={}
        for k,t in (("download","Download"),("upload","Upload"),("ping","Latência TCP")):
            c=box(row,weight=1);titulo_m=label(t,"sub");titulo_m.setWordWrap(True);c.addWidget(titulo_m);v=label("—","metric");v.setWordWrap(True);c.addWidget(v);self.medidas[k]=v
        self.comparacao=label("","sub");self.comparacao.setWordWrap(True);speed.addWidget(self.comparacao)
        self.aviso=label("Medição de uma conexão TCP. Servidor, Wi-Fi e rota podem influenciar o resultado.","sub");self.aviso.setWordWrap(True);speed.addWidget(self.aviso)
        l.addStretch()
    def consentimento(self):
        """M-Lab publica IP e resultados; autorização explícita antes de descobrir servidores."""
        if self.consentiu:return True
        self.consentiu=self.janela.confirm("O M-Lab registra seu IP público e resultados em um conjunto de dados público. O teste usa a conexão (pode consumir dados). Política: https://www.measurementlab.net/privacy/","Autorizar M-Lab")
        return self.consentiu
    def estado(self,ativo):
        """Desabilita controles concorrentes do painel e preserva a navegação."""
        self.ativo=ativo
        for b in (self.btn_diag,self.btn_speed,self.btn_servidor,self.combo):b.setEnabled(not ativo)
        self.btn_opt.setEnabled(not ativo and recomenda_dns(self.atual))
    def executar(self,fn,receber):
        """Usa o worker existente para impedir bloqueio da GUI."""
        if self.ativo or self.janela.busy:return
        self.estado(True)
        def fim(r):
            self.estado(False);self.barra.hide();self.cancelar.hide();receber(r)
        self.janela.worker(fn,fim)
    def consultar(self):
        if self.ativo or self.janela.busy:return
        self.barra.show();self.detalhe.setText("Verificando conexão, gateway, DNS e pacotes…")
        self.executar(diagnosticar,self.receber_diag)
    def receber_diag(self,d):
        """Mostra medidas verificadas e recomenda apenas ações justificadas."""
        if isinstance(d,Exception):
            self.atual=None;self.btn_opt.setEnabled(False)
            for v in self.valores.values():v.setText("—")
            self.detalhe.setText("Não foi possível concluir o diagnóstico.");return
        self.atual=d;self.btn_opt.setEnabled(recomenda_dns(d))
        externo=d.get("externo") or {};local=d.get("local") or {}
        fmt=lambda n,u:f"{n:.1f} {u}" if n is not None else "—"
        for k,v in dict(interfaces=str(d.get("ativas",0)),rota="Encontrada" if d.get("gateways") else "Ausente",
                        dns="Responde" if d.get("dns") else "Sem resposta",ping=fmt(externo.get("ping"),"ms"),
                        perda=fmt(externo.get("perda"),"%"),jitter=fmt(externo.get("jitter"),"ms")).items():self.valores[k].setText(v)
        msg="Suspeita de resolução DNS. É possível limpar o cache e repetir o teste." if recomenda_dns(d) else (
            "Nenhum ajuste automático indicado." if d.get("dns") and d.get("gateways") else "Confira o adaptador, roteador ou DNS nas ferramentas avançadas.")
        self.detalhe.setText(msg+" Ping do gateway: "+fmt(local.get("ping"),"ms")+". Ausência de resposta ICMP não prova falta de Internet.")
    def otimizar(self):
        if self.ativo or self.janela.busy or not recomenda_dns(self.atual):return
        if not self.janela.confirm("Limpar o cache DNS do Windows e repetir o diagnóstico? Nenhum servidor DNS ou IP será alterado.","Otimizar DNS"):return
        self.barra.show();self.detalhe.setText("Revalidando diagnóstico e limpando DNS quando indicado…")
        self.executar(otimizar_dns,self.receber_otimizacao)
    def receber_otimizacao(self,r):
        if isinstance(r,Exception):
            self.detalhe.setText("Otimização não concluída. Execute o diagnóstico novamente.");return
        antes,depois,alterou=r;self.receber_diag(depois)
        texto="Cache DNS limpo." if alterou else "Nenhuma alteração necessária."
        texto+=" DNS: "+("responde" if antes.get("dns") else "sem resposta")+" → "+("responde" if depois.get("dns") else "sem resposta")+"."
        if antes.get("gateway")!=depois.get("gateway"):texto+=" Rota mudou: comparação de latência não conclusiva."
        else:
            for k,t in (("ping","Ping"),("perda","Perda"),("jitter","Variação")):
                a=(antes.get("externo") or {}).get(k);b=(depois.get("externo") or {}).get(k)
                if a is not None and b is not None:texto+=f" {t}: {a:.1f} → {b:.1f} "+("%." if k=="perda" else "ms.")
        self.detalhe.setText(texto)
        self.janela.complete("Diagnosticar rede",("Concluído" if alterou else "Sem necessidade",texto),mostrar_popup=False)
    def escolher(self):
        if self.ativo or self.janela.busy or not self.consentimento():return
        self.status_teste.setText("Buscando servidores disponíveis…")
        self.executar(servidores,self.receber_servidores)
    def receber_servidores(self,r):
        if isinstance(r,Exception):self.status_teste.setText("Servidores indisponíveis. Tente novamente.");return
        self.combo.clear();self.combo.addItem("Servidor automático",None)
        for p in r:self.combo.addItem(f"{p['cidade']} · {p['pais']} — {p['machine'].split('.')[0]}",p["machine"])
        self.combo.showPopup();self.status_teste.setText(f"{len(r)} servidor(es) retornados pelo M-Lab.")
    def iniciar_teste(self):
        if self.ativo or self.janela.busy or not self.consentimento():return
        escolhido=self.combo.currentData() or (self.baseline["machine"] if self.baseline else None);self.stop.clear();self.cancelar.show();self.inicio=time.monotonic()
        for v in self.medidas.values():v.setText("—")
        self.comparacao.clear();self.vel.mostrar("Download",0);self.status_teste.setText("Localizando servidor…")
        def tarefa():
            alvos=servidores()
            alvo=next((p for p in alvos if p["machine"]==escolhido),None) if escolhido else alvos[0]
            if alvo is None:raise RuntimeError("Servidor selecionado indisponível. Escolha novamente.")
            if self.stop.is_set():raise InterruptedError("Teste cancelado.")
            self.servidor_atual.emit(f"{alvo['cidade']} · {alvo['pais']} — {alvo['machine'].split('.')[0]}")
            return medir(alvo,self.amostra.emit,self.stop)
        self.executar(tarefa,self.receber_teste)
    def receber_amostra(self,modo,v,ping):
        """Um único ponteiro; resultado final é apresentado após a medição."""
        self.vel.mostrar(modo.title(),v)
        self.medidas[modo].setText(f"{v:.1f} Mbps")
        if ping is not None:self.medidas["ping"].setText(f"{ping:.1f} ms")
    def receber_teste(self,r):
        if isinstance(r,Exception):
            self.status_teste.setText("Teste cancelado." if isinstance(r,InterruptedError) else "Teste incompleto. Escolha outro servidor se o anterior estiver indisponível.")
            for v in self.medidas.values():v.setText("—")
            self.vel.mostrar("Download",0);return
        for k,v in self.medidas.items():v.setText("—" if r[k] is None else f"{r[k]:.1f} "+("ms" if k=="ping" else "Mbps"))
        self.vel.mostrar("Upload",r["upload"])
        self.status_teste.setText("Teste concluído · "+r["machine"].split(".")[0])
        if self.baseline and self.baseline["machine"]==r["machine"]:
            self.comparacao.setText(f"Teste anterior → atual (mesmo servidor): download {self.baseline['download']:.1f} → {r['download']:.1f} Mbps · upload {self.baseline['upload']:.1f} → {r['upload']:.1f} Mbps.")
        elif self.baseline:self.comparacao.setText("Servidor diferente: resultados não comparados.")
        self.baseline=r
