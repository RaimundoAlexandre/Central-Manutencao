"""Painel de rede com diagnósticos comparáveis e velocímetro Qt independente."""
import math
import time
from threading import Event
from PySide6.QtCore import Qt,QRectF,QPointF,Signal,Property,QPropertyAnimation,QEasingCurve,QTimer
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QConicalGradient,QBrush
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QComboBox,QSizePolicy,QBoxLayout,QFrame
from componentes import box,label,button,barra_progresso,IconeLabel
from tema import tom
from rede_motor import diagnosticar,recomenda_dns,recomendacoes,otimizar_rede,desfazer_rede,diario_rede,servidores,medir

def nome_servidor(alvo):
    """Rótulo de localização; nome técnico permanece acessível no tooltip."""
    cidade=str(alvo.get("cidade") or "Local não informado").strip()
    pais=str(alvo.get("pais") or "").strip()
    return " · ".join(x for x in (cidade,pais) if x)

class Velocimetro(QWidget):
    """Ponteiro com escala crescente por fase; sem leitura inicial fictícia."""
    def __init__(self,parent=None):
        super().__init__(parent);self.setMinimumHeight(158);self.setMaximumHeight(300);self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred);self._valor=0.;self.modo="Download";self.escala=100;self.medido=False
        self.anim=QPropertyAnimation(self,b"valor",self);self.anim.setDuration(180);self.anim.setEasingCurve(QEasingCurve.OutCubic)
    def get_valor(self):return self._valor
    def set_valor(self,v):self._valor=float(v);self.update()
    valor=Property(float,get_valor,set_valor)
    def reiniciar(self,modo="Download"):
        """Estado sem medição; a escala reinicia somente em uma nova fase."""
        self.anim.stop();self.modo=modo;self.escala=100;self.medido=False;self.set_valor(0.)

    def mostrar(self,modo,v):
        """Atualiza somente a grandeza medida, sem extrapolar o ponteiro."""
        if not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:return
        if modo!=self.modo:self.reiniciar(modo)
        self.medido=True
        while v>self.escala:self.escala*=2
        self.anim.stop();self.anim.setStartValue(self._valor);self.anim.setEndValue(float(v));self.anim.start()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        escala=max(.01,min((self.width()-8)/310,(self.height()-8)/222))
        p.translate(self.width()/2,self.height()/2+23*escala);p.scale(escala,escala)
        r=100;rect=QRectF(-r,-r,2*r,2*r)
        p.setPen(QPen(QColor(tom("trilho")),9,Qt.SolidLine,Qt.RoundCap));p.drawArc(rect,-45*16,270*16)
        cor=QColor(tom("grafico"));amplitude=int(270*16*max(0,min(1,self._valor/self.escala)))
        halo=QColor(cor);halo.setAlpha(46)
        if self.medido and amplitude:
            p.setPen(QPen(halo,15,Qt.SolidLine,Qt.RoundCap));p.drawArc(rect,225*16,-amplitude)
            grad=QConicalGradient(QPointF(0,0),225);grad.setColorAt(0,cor);grad.setColorAt(.65,QColor(tom("acento")));grad.setColorAt(1,cor)
            p.setPen(QPen(QBrush(grad),8,Qt.SolidLine,Qt.RoundCap));p.drawArc(rect,225*16,-amplitude)
        p.setPen(QPen(cor,1.4))
        for i in range(26):
            a=math.radians(225-i*270/25);p.drawLine(QPointF(91*math.cos(a),-91*math.sin(a)),QPointF(96*math.cos(a),-96*math.sin(a)))
        for i in range(6):
            a=math.radians(225-i*54);x=119*math.cos(a);y=-119*math.sin(a)
            p.setPen(QColor(tom("secundario")));p.setFont(QFont("Segoe UI",8))
            p.drawText(QRectF(x-25,y-8,50,16),Qt.AlignCenter,str(round(i*self.escala/5)))
        ang=math.radians(225-270*max(0,min(1,self._valor/self.escala)))
        p.setPen(QPen(QColor(tom("acento")),3,Qt.SolidLine,Qt.RoundCap));p.drawLine(QPointF(0,0),QPointF(82*math.cos(ang),-82*math.sin(ang)))
        p.setBrush(QColor(tom("acento")));p.setPen(Qt.NoPen);p.drawEllipse(QPointF(0,0),5,5)
        p.setPen(QColor(tom("texto")));p.setFont(QFont("Segoe UI",21,QFont.Bold))
        p.drawText(QRectF(-135,10,270,37),Qt.AlignCenter,f"{self._valor:.1f}" if self.medido else "—")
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
        try:self.reversoes=diario_rede()
        except (OSError,ValueError):self.reversoes=[]
        self.ultimo_resultado=None
        l=QBoxLayout(QBoxLayout.LeftToRight,self);self.layout_principal=l;l.setContentsMargins(3,4,3,4);l.setSpacing(8)
        card=box(l,weight=2);card.setContentsMargins(8,8,8,8);card.setSpacing(5)
        self.cartao_diag=card
        titulo=label("Diagnóstico de conexão","heading");titulo.setWordWrap(True);titulo.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);card.addWidget(titulo)
        row=QHBoxLayout();row.setSpacing(4);card.addLayout(row)
        self.btn_diag=janela.action("Diagnosticar rede","activity","blue");self.btn_diag.setText("Diagnosticar");row.addWidget(self.btn_diag)
        self.btn_opt=button("Otimizar",self.otimizar);row.addWidget(self.btn_opt)
        grid=QGridLayout();grid.setSpacing(5);card.addLayout(grid,1);self.valores={}
        for i,(chave,titulo) in enumerate((("interfaces","Interfaces"),("rota","Rota padrão"),("dns","DNS"),("ping","Ping externo"),("perda","Perda"),("jitter","Jitter"))):
            quadro=QFrame();quadro.setProperty("medidaRede",True);cl=QVBoxLayout(quadro);cl.setContentsMargins(8,6,8,6);cl.setSpacing(3)
            cl.addWidget(IconeLabel({"interfaces":"network","rota":"network","dns":"shield","ping":"activity","perda":"activity","jitter":"activity"}[chave],22,acento="azul"),0,Qt.AlignLeft)
            rotulo=label(titulo,"sub");rotulo.setWordWrap(True);rotulo.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);cl.addWidget(rotulo)
            v=label("—","section");v.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);cl.addWidget(v);grid.addWidget(quadro,i//2,i%2);self.valores[chave]=v
        self.detalhe=label("Inicie o diagnóstico para verificar sua conexão.","sub");self.detalhe.setWordWrap(True);card.addWidget(self.detalhe)
        self.detalhe.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.barra=barra_progresso(8,False,False);self.barra.hide();card.addWidget(self.barra)
        self.detalhes_btn=button("Ver detalhes",self.detalhes_diag);card.addWidget(self.detalhes_btn);self.detalhes_btn.setEnabled(False)
        self.btn_reverter=button("Desfazer ajustes",self.reverter);self.btn_reverter.setVisible(bool(self.reversoes));card.addWidget(self.btn_reverter)
        speed=box(l,weight=3);speed.setContentsMargins(8,8,8,8);speed.setSpacing(4)
        self.cartao_speed=speed
        header=QHBoxLayout();speed.addLayout(header);titulo=label("Teste de velocidade","heading");titulo.setWordWrap(True);titulo.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);header.addWidget(titulo,1)
        self.cancelar=button("Cancelar",self.stop.set);self.cancelar.hide();header.addWidget(self.cancelar)
        self.btn_speed=button("Iniciar teste",self.iniciar_teste,style="blue");header.addWidget(self.btn_speed)
        row=QHBoxLayout();row.setSpacing(4);speed.addLayout(row);self.combo=QComboBox();self.combo.addItem("Servidor automático",None);self.combo.setMinimumWidth(95);self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.combo.setMinimumContentsLength(8);row.addWidget(self.combo,1)
        self.btn_servidor=button("Servidores",self.escolher);self.btn_servidor.setToolTip("Escolher servidor do M-Lab");row.addWidget(self.btn_servidor)
        self.status_teste=label("M-Lab · nenhuma medição realizada","sub");self.status_teste.setWordWrap(True);self.status_teste.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);speed.addWidget(self.status_teste)
        self.vel=Velocimetro();self.vel.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding);speed.addWidget(self.vel,1)
        row=QHBoxLayout();row.setSpacing(4);speed.addLayout(row);self.medidas={}
        for k,t in (("download","Download"),("upload","Upload"),("ping","Latência TCP")):
            c=box(row,weight=1);c.setContentsMargins(8,7,8,7);c.setSpacing(3);titulo_m=label(t,"sub");titulo_m.setWordWrap(True);titulo_m.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);c.addWidget(titulo_m);v=label("—","section");v.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);c.addWidget(v);self.medidas[k]=v
        self.comparacao=label("","sub");self.comparacao.setWordWrap(True);self.comparacao.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);speed.addWidget(self.comparacao)
        self.aviso=label("M-Lab · uma conexão TCP","sub");self.aviso.setWordWrap(True);self.aviso.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);self.aviso.setToolTip("Servidor, Wi-Fi e rota podem influenciar o resultado.");speed.addWidget(self.aviso)
        self.timer=QTimer(self);self.timer.setInterval(1000);self.timer.timeout.connect(self.atualizar_tempo)
        self.fase=""
    def reflow(self,largura):
        """Preserva os dois cartões na fonte normal; amplia verticalmente se
        a fonte de acessibilidade não couber. Nunca corta controles na horizontal.
        """
        # Mede botões e textos reais após o tema ser aplicado, não a largura
        # anterior da área de rolagem (que pode estar expandida pelo próprio layout).
        minimo=self.cartao_diag.minimumSize().width()+self.cartao_speed.minimumSize().width()+14
        lado_a_lado=minimo<=largura
        self.layout_principal.setDirection(QBoxLayout.LeftToRight if lado_a_lado else QBoxLayout.TopToBottom)
        area=getattr(self.janela,"rede_area",None)
        if area is not None:
            area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    def atualizar_tempo(self):
        """Tempo real decorrido; nunca inventa percentual de uma consulta."""
        self.barra.setToolTip(f"{self.fase} · {int(time.monotonic()-self.inicio)} s")
        if self.barra.isVisible():self.detalhe.setText(self.barra.toolTip())
    def detalhes_diag(self):
        """Consulta detalhada em uma aba de diálogo, sem poluir o resumo."""
        from relatorios_visuais import dialogo,cartao_campos,fechar
        if not self.atual:return
        d=self.atual
        def valor(x):return "Não informado" if x is None or x=="" else str(x)
        tcp=d.get("tcp") or {}
        linhas=[("Velocidade negociada",d.get("velocidade")),("MTU",d.get("mtu")),("Erros/descartes durante amostra",d.get("erros_delta")),("RSS",d.get("rss")),("Autoajuste TCP",tcp.get("AutoTuningLevelEffective")),("LSO",d.get("lso")),("Checksum",d.get("checksum")),("Buffers",d.get("buffers")),("Gateway", (d.get("local") or {}).get("ping"))]
        dlg,lay=dialogo(self,"Detalhes do diagnóstico","Parâmetros consultados da conexão.","network",620,450)
        lay.addWidget(cartao_campos(linhas),1)
        fechar(lay,dlg,"\n".join(f"{k}: {valor(v)}" for k,v in linhas))
        dlg.exec();dlg.deleteLater()
    def consentimento(self):
        """M-Lab publica IP e resultados; autorização explícita antes de descobrir servidores."""
        if self.consentiu:return True
        self.consentiu=self.janela.confirm("O M-Lab registra seu IP público e resultados em um conjunto de dados público. O teste usa a conexão (pode consumir dados). Política: https://www.measurementlab.net/privacy/","Autorizar M-Lab")
        return self.consentiu
    def estado(self,ativo):
        """Desabilita controles concorrentes do painel e preserva a navegação."""
        self.ativo=ativo
        for b in (self.btn_diag,self.btn_speed,self.btn_servidor,self.combo):b.setEnabled(not ativo)
        self.btn_opt.setEnabled(not ativo);self.btn_reverter.setEnabled(not ativo)
    def executar(self,fn,receber):
        """Usa o worker existente para impedir bloqueio da GUI."""
        if self.ativo or self.janela.busy:return
        self.estado(True)
        def fim(r):
            self.estado(False);self.barra.hide();self.timer.stop();self.cancelar.hide();self.btn_speed.show();receber(r);self.janela.reflow()
        self.janela.worker(fn,fim)
    def consultar(self):
        if self.ativo or self.janela.busy:return
        self.inicio=time.monotonic();self.fase="Verificando conexão";self.barra.setRange(0,0);self.barra.show();self.timer.start();self.atualizar_tempo()
        self.executar(diagnosticar,self.receber_diag)
    def receber_diag(self,d):
        """Mostra medidas verificadas e recomenda apenas ações justificadas."""
        if isinstance(d,Exception):
            self.atual=None;self.detalhes_btn.setEnabled(False)
            for v in self.valores.values():v.setText("—")
            self.detalhe.setText("Não foi possível concluir o diagnóstico.");return
        self.atual=d;self.detalhes_btn.setEnabled(True);self.btn_opt.setEnabled(True)
        externo=d.get("externo") or {};local=d.get("local") or {}
        fmt=lambda n,u:f"{n:.1f} {u}" if n is not None else "—"
        for k,v in dict(interfaces=str(d.get("ativas",0)),rota="Encontrada" if d.get("gateways") else "Ausente",
                        dns="Responde" if d.get("dns") else "Sem resposta",ping=fmt(externo.get("ping"),"ms"),
                        perda=fmt(externo.get("perda"),"%"),jitter=fmt(externo.get("jitter"),"ms")).items():self.valores[k].setText(v)
        a=recomendacoes(d)
        msg=("Ajustes disponíveis: "+", ".join({"dns":"DNS","tcp":"TCP","rss":"RSS"}[x] for x in a)) if a else ("Nenhum ajuste identificado." if d.get("dns") and d.get("gateways") else "Conexão requer atenção.")
        if d.get("tcp") is None or not d.get("adaptador") or d.get("erros_delta") is None:msg+=" Algumas verificações inconclusivas."
        self.detalhe.setText(msg)
        self.detalhe.setToolTip("Ping do gateway: "+fmt(local.get("ping"),"ms")+". Ausência de ICMP não prova falha de Internet.")
    def otimizar(self):
        """Otimizar está disponível; avalia antes de permitir qualquer ajuste."""
        if self.ativo or self.janela.busy:return
        if self.atual is None:
            self.janela.start("Diagnosticar rede");return
        a=recomendacoes(self.atual)
        if not a:
            self.detalhe.setText("Nenhum ajuste seguro indicado. Revise os detalhes ou repita o diagnóstico.");return
        nomes={"dns":"Limpar cache DNS","tcp":"Restaurar autoajuste TCP normal","rss":"Ativar RSS (se suportado)"}
        if not self.janela.confirm("\n".join(nomes[x] for x in a)+"\nA conexão pode sofrer interrupção; o ganho não é garantido.","Otimizar conexão"):return
        self.inicio=time.monotonic();self.fase="Aplicando ajustes revisados";self.barra.setRange(0,0);self.barra.show();self.timer.start();self.atualizar_tempo()
        self.executar(lambda:otimizar_rede(self.atual),self.receber_otimizacao)
    def receber_otimizacao(self,r):
        """Compara medições e registra ações, sem prometer ganho."""
        if isinstance(r,Exception):
            self.detalhe.setText("Otimização não concluída. Execute o diagnóstico novamente.");return
        antes,depois,aplicados,falhas,reversoes=r
        self.reversoes.extend(x for x in reversoes if x not in self.reversoes)
        self.btn_reverter.setVisible(bool(self.reversoes))
        if depois:self.receber_diag(depois)
        texto=("Aplicados: "+", ".join(aplicados)) if aplicados else "Nenhuma alteração efetuada."
        if falhas:texto+=" · Falhas: "+", ".join(falhas)
        if depois and antes.get("gateway")==depois.get("gateway"):
            for k,t in (("ping","Ping"),("perda","Perda"),("jitter","Jitter")):
                a=(antes.get("externo") or {}).get(k);b=(depois.get("externo") or {}).get(k)
                if a is not None and b is not None:texto+=f" · {t}: {a:.1f} → {b:.1f} "+("%" if k=="perda" else "ms")
        else:texto+=" · Comparação inconclusiva."
        self.detalhe.setText(texto);self.detalhe.setToolTip(texto)
        self.janela.complete("Otimizar rede",("Parcial" if falhas or not depois else "Concluído",texto),mostrar_popup=False)
    def reverter(self):
        """Reverte apenas ajustes efetivamente registrados."""
        if not self.reversoes or self.ativo or self.janela.busy:return
        if not self.janela.confirm("Restaurar configurações TCP/RSS anteriores?","Desfazer ajustes"):return
        def fim(r):
            if isinstance(r,Exception):self.detalhe.setText("Reversão não concluída.");return
            self.reversoes=r;self.btn_reverter.setVisible(bool(r));self.atual=None
            self.detalhe.setText("Reversão parcial." if r else "Ajustes anteriores restaurados.")
        self.executar(lambda:desfazer_rede(list(self.reversoes)),fim)
    def escolher(self):
        if self.ativo or self.janela.busy or not self.consentimento():return
        self.status_teste.setText("Buscando servidores disponíveis…")
        self.executar(servidores,self.receber_servidores)
    def receber_servidores(self,r):
        if isinstance(r,Exception):self.status_teste.setText("Servidores indisponíveis. Tente novamente.");return
        self.combo.clear();self.combo.addItem("Servidor automático",None)
        nomes=[nome_servidor(p) for p in r];vistos={}
        for p,nome in zip(r,nomes):
            vistos[nome]=vistos.get(nome,0)+1
            rotulo=nome+f" · Servidor {vistos[nome]}" if nomes.count(nome)>1 else nome
            self.combo.addItem(rotulo,p["machine"])
            self.combo.setItemData(self.combo.count()-1,p["machine"],Qt.ToolTipRole)
        self.combo.showPopup();self.status_teste.setText(f"{len(r)} servidor(es) retornados pelo M-Lab.")
    def iniciar_teste(self):
        if self.ativo or self.janela.busy or not self.consentimento():return
        escolhido=self.combo.currentData();self.stop.clear();self.cancelar.show();self.btn_speed.hide();self.inicio=time.monotonic()
        for v in self.medidas.values():v.setText("—");v.setToolTip("")
        self.comparacao.clear();self.vel.reiniciar("Download");self.status_teste.setToolTip("");self.status_teste.setText("Localizando servidor…")
        def tarefa():
            alvos=servidores()
            alvo=next((p for p in alvos if p["machine"]==escolhido),None) if escolhido else alvos[0]
            if alvo is None:raise RuntimeError("Servidor selecionado indisponível. Escolha novamente.")
            if self.stop.is_set():raise InterruptedError("Teste cancelado.")
            self.servidor_atual.emit(nome_servidor(alvo))
            return medir(alvo,self.amostra.emit,self.stop)
        self.executar(tarefa,self.receber_teste)
    def receber_amostra(self,modo,v,ping):
        """Ponteiro compartilhado; preserva a latência inicial e as fases anteriores."""
        if modo=="ping":
            self.medidas["ping"].setText(f"{v:.1f} ms");return
        if modo.startswith("fase_"):
            self.vel.reiniciar(modo[5:].title());return
        self.vel.mostrar(modo.title(),v)
        self.medidas[modo].setText(f"{v:.1f} Mbps")
        # MinRTT TCP durante transferência não substitui a latência inicial.
    def receber_teste(self,r):
        """Mantém resultados até iniciar outro teste; histórico não contém tokens."""
        if isinstance(r,Exception):
            texto="Teste cancelado." if isinstance(r,InterruptedError) else "Servidor indisponível. Tente outro."
            self.status_teste.setText(texto);self.janela.complete("Teste de velocidade",("Incompleto",texto),mostrar_popup=False);return
        self.ultimo_resultado=r
        for k,v in self.medidas.items():
            if r.get(k) is not None:v.setText(f"{r[k]:.1f} "+("ms" if k=="ping" else "Mbps"))
            elif v.text()!="—":v.setText("≈ "+v.text());v.setToolTip("Amostra parcial, não confirmada; não é o resultado final.")
        if r.get("upload_estimativa") is not None:self.medidas["upload"].setText(f"≈ {r['upload_estimativa']:.1f} Mbps");self.medidas["upload"].setToolTip("Estimativa local, não confirmada pelo servidor.")
        if r.get("upload_origem")=="tcp" and r.get("upload") is not None:
            self.medidas["upload"].setText(f"{r['upload']:.1f} Mbps (TCP)")
            self.medidas["upload"].setToolTip("Bytes recebidos pelo servidor em TCP, incluindo overhead.")
        completo=r.get("download") is not None and r.get("upload") is not None
        if r.get("upload") is not None:self.vel.mostrar("Upload",r["upload"])
        elif r.get("download") is not None:self.vel.mostrar("Download",r["download"])
        estado="Cancelado" if r.get("cancelado") else "Concluído" if completo else "Incompleto"
        self.status_teste.setText(estado+" · "+r["machine"].split(".")[0])
        erros=" ".join(r.get("erros",[]))
        if erros:self.status_teste.setToolTip(erros);self.comparacao.setText(erros)
        if completo and self.baseline and self.baseline["machine"]==r["machine"] and self.baseline.get("upload_origem")==r.get("upload_origem"):
            self.comparacao.setText(f"Anterior → atual: ↓ {self.baseline['download']:.1f} → {r['download']:.1f} · ↑ {self.baseline['upload']:.1f} → {r['upload']:.1f} Mbps.")
        if completo:self.baseline=r
        self.janela.complete("Teste de velocidade",(estado," · ".join(f"{k}: {v.text()}" for k,v in self.medidas.items())+" "+erros),mostrar_popup=False)
