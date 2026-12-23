"""Painel de áudio integrado; controles explícitos e medição sob demanda."""
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QTabWidget,QScrollArea,QWidget,QSlider,QCheckBox,QProgressBar
from componentes import painel,box,button,label,IconeLabel
from desempenho import Tarefa
from sistema import launch
from visual import confirmar
import audio_windows as audio

class TelaSom(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Som");self.resize(890,540)
        self.job=None;self.meter_job=None;self.medicao=None;self.first=True
        l=QVBoxLayout(self);painel(l,"Som","Dispositivos de entrada e saída • volume, mudo e sinal real.","speaker")
        self.tabs=QTabWidget();l.addWidget(self.tabs,1);self.cards=[]
        for nome in ("Saídas de áudio","Entradas de áudio"):
            scroll=QScrollArea();scroll.setWidgetResizable(True);w=QWidget();v=QVBoxLayout(w);scroll.setWidget(w);self.tabs.addTab(scroll,nome);self.cards.append(v)
        self.status=label("Aguardando consulta","sub");self.status.setWordWrap(True);l.addWidget(self.status)
        row=QHBoxLayout();l.addLayout(row);self.refresh=button("Atualizar",lambda:self.executar(audio.consultar),style="blue");row.addWidget(self.refresh)
        row.addWidget(button("Alterar dispositivo padrão / testes",lambda:launch("ms-settings:sound")))
        row.addWidget(button("Drivers de áudio",self.drivers));row.addStretch();row.addWidget(button("Fechar",self.reject))
        self.timer=QTimer(self);self.timer.setInterval(500);self.timer.timeout.connect(self.amostra)
    def drivers(self):
        """Detalhes dos controladores permanecem acessíveis na apresentação anterior."""
        if self.job:return
        from paineis_consulta import TelaConsultaVisual
        dlg=TelaConsultaVisual(self,"Som");dlg.exec();dlg.deleteLater()
    def showEvent(self,e):
        super().showEvent(e)
        if self.first:self.first=False;self.executar(audio.consultar)
    def executar(self,fn):
        if self.job or self.meter_job:return
        self.timer.stop();self.medicao=None;self.tabs.setEnabled(False);self.refresh.setEnabled(False);self.status.setText("Consultando…")
        self.job=Tarefa(fn,self);self.job.resultado.connect(self.render);self.job.finished.connect(self.fim);self.job.start()
    def fim(self):
        self.job.deleteLater();self.job=None;self.tabs.setEnabled(True);self.refresh.setEnabled(True)
    def render(self,r):
        for l in self.cards:
            while l.count():
                item=l.takeAt(0)
                if item.widget():item.widget().hide();item.widget().deleteLater()
        if isinstance(r,Exception):self.status.setText("Áudio indisponível: "+str(r));return
        self.status.setText(f"{len(r)} dispositivos consultados • padrão multimídia indicado.")
        for d in r:
            c=box(self.cards[d["fluxo"]]);row=QHBoxLayout();c.addLayout(row)
            row.addWidget(IconeLabel("speaker" if d["fluxo"]==0 else "headphones",26,"actionIcon",36))
            t=label(d["nome"],"section");t.setWordWrap(True);row.addWidget(t,1)
            st={1:"Ativo",2:"Desativado",4:"Não presente",8:"Desconectado"}.get(d["estado"],"Desconhecido")
            row.addWidget(label(st+(" • Padrão" if d["padrao"] else ""),"success" if d["estado"]==1 else "sub"))
            if d["volume"] is None:continue
            ctl=QHBoxLayout();c.addLayout(ctl);ctl.addWidget(label("Volume","sub"))
            slider=QSlider(Qt.Horizontal);slider.setRange(0,100);slider.setValue(d["volume"]);ctl.addWidget(slider,1)
            pct=label(str(d["volume"])+"%","sub");ctl.addWidget(pct);slider.valueChanged.connect(lambda v,p=pct:p.setText(f"{v}%"))
            mute=QCheckBox("Silenciar");mute.setChecked(d["mudo"]);ctl.addWidget(mute)
            ctl.addWidget(button("Aplicar",lambda a=d,s=slider,m=mute:self.aplicar(a,s.value(),m.isChecked())))
            meter=QProgressBar();meter.setRange(0,100);meter.setFormat("Sinal: %p%");meter.setValue(0);meter.hide()
            c.addWidget(button("Medir sinal / parar",lambda a=d,b=meter:self.medir(a,b)),0,Qt.AlignLeft);c.addWidget(meter)
        for l in self.cards:l.addStretch()
    def aplicar(self,d,v,m):
        self.timer.stop();self.medicao=None
        if self.meter_job:self.status.setText("Aguarde a amostra atual e tente novamente.");return
        if getattr(self.parent(),"busy",False):self.status.setText("Aguarde a manutenção.");return
        if confirmar(self,f"Alterar {d['nome']} para volume {v}%"+(" e silenciado" if m else "")+"?","Aplicar"):
            self.executar(lambda:audio.alterar(d["id"],v,m))
    def medir(self,d,bar):
        if self.job:return
        anterior=self.medicao
        if anterior:anterior[1].hide()
        if anterior and anterior[0]==d["id"]:self.medicao=None;self.timer.stop();return
        self.medicao=(d["id"],bar);bar.show();self.timer.start();self.amostra()
    def amostra(self):
        if not self.medicao or self.job or self.meter_job:return
        ident,bar=self.medicao
        self.meter_job=Tarefa(lambda:audio.pico(ident),self)
        self.meter_job.resultado.connect(lambda r:self.receber_pico(ident,bar,r))
        self.meter_job.finished.connect(self.fim_pico);self.meter_job.start()
    def receber_pico(self,ident,bar,r):
        """Só usa o resultado se ainda pertence ao dispositivo selecionado."""
        if self.medicao!=(ident,bar):return
        if isinstance(r,Exception):
            self.timer.stop();self.medicao=None;bar.hide();self.status.setText("Sinal indisponível: "+str(r))
        else:bar.setValue(r)
    def fim_pico(self):
        self.meter_job.deleteLater();self.meter_job=None
    def reject(self):
        self.timer.stop();self.medicao=None
        if not self.job and not self.meter_job:super().reject()
    def closeEvent(self,e):
        self.timer.stop();self.medicao=None
        if self.job or self.meter_job:e.ignore()
        else:self.timer.stop();super().closeEvent(e)
