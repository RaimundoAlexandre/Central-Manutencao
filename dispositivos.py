"""Inventário PnP categorizado, com drivers locais e nova detecção sob demanda."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QTreeWidget,QTreeWidgetItem,QLineEdit,QComboBox,QPlainTextEdit,QFileDialog
from componentes import painel,box,label,button,icone
from desempenho import Tarefa
from sistema import read_json,run,SYS,launch
from visual import confirmar
import csv

CATEGORIAS={"Display":("Adaptadores de vídeo","monitor"),"Processor":("Processadores","cpu"),
 "DiskDrive":("Unidades de disco","disk"),"Net":("Adaptadores de rede","network"),
 "MEDIA":("Áudio e multimídia","speaker"),"AudioEndpoint":("Entradas e saídas de áudio","speaker"),
 "USB":("Controladores USB","settings"),"HIDClass":("Dispositivos de interface humana","monitor"),
 "Bluetooth":("Bluetooth","network"),"System":("Dispositivos do sistema","settings"),
 "Unknown":("Dispositivos desconhecidos","shield")}

def consultar():
    """Cruza o identificador PnP exato com os dados do driver; não instala nada."""
    dados=read_json("""
    $drivers=@{}
    Get-CimInstance Win32_PnPSignedDriver -ErrorAction SilentlyContinue | ForEach-Object {
      if($_.DeviceID){$drivers[$_.DeviceID]=$_}
    }
    $r=@(Get-PnpDevice -PresentOnly -ErrorAction Stop | ForEach-Object {
      $p=$_;$d=$drivers[$p.InstanceId]
      [pscustomobject]@{Nome=$p.FriendlyName;Classe=$p.Class;Estado=$p.Status;Problema=$p.Problem;
      Id=$p.InstanceId;Fabricante=$d.Manufacturer;Fornecedor=$d.DriverProviderName;
      Versao=$d.DriverVersion;Data=if($d.DriverDate){[string]$d.DriverDate}else{$null};INF=$d.InfName}
    })
    ConvertTo-Json -InputObject $r -Depth 4 -Compress
    """)
    if not isinstance(dados,list):raise ValueError("Consulta PnP inválida.")
    return dados

def problema(d):
    return d.get("Estado") in ("Error","Degraded") or d.get("Problema") not in (None,0,"0","CM_PROB_NONE")

class TelaDispositivos(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Gerenciar dispositivos");self.resize(960,550);self.job=None;self.dados=[];self.first=True
        l=QVBoxLayout(self);painel(l,"Gerenciar dispositivos","Hardware presente, estado e drivers registrados.","monitor")
        self.resumo=label("Aguardando consulta…","sub");l.addWidget(self.resumo)
        row=QHBoxLayout();l.addLayout(row);self.busca=QLineEdit();self.busca.setPlaceholderText("Pesquisar dispositivo…");row.addWidget(self.busca,1)
        self.filtro=QComboBox();self.filtro.addItems(["Todos","Com problemas","Desconhecidos"]);row.addWidget(self.filtro)
        area=QHBoxLayout();l.addLayout(area,1);self.tree=QTreeWidget();self.tree.setHeaderHidden(True);area.addWidget(self.tree,3)
        c=box(area,weight=2);c.addWidget(label("Detalhes do dispositivo","section"));self.detalhe=QPlainTextEdit();self.detalhe.setReadOnly(True);c.addWidget(self.detalhe,1)
        row=QHBoxLayout();l.addLayout(row);self.refresh=button("Atualizar lista",lambda:self.executar(consultar),style="blue");row.addWidget(self.refresh)
        self.scan=button("Verificar hardware",self.detectar);row.addWidget(self.scan)
        row.addWidget(button("Exportar CSV",self.exportar));row.addStretch();row.addWidget(button("Drivers oficiais",lambda:launch("ms-settings:windowsupdate-optionalupdates")));row.addWidget(button("Abrir no Windows",lambda:launch("devmgmt.msc")))
        self.busca.textChanged.connect(self.render);self.filtro.currentIndexChanged.connect(self.render);self.tree.currentItemChanged.connect(self.selecionar)
    def showEvent(self,e):
        super().showEvent(e)
        if self.first:self.first=False;self.executar(consultar)
    def executar(self,fn):
        if self.job:return
        self.refresh.setEnabled(False);self.scan.setEnabled(False);self.resumo.setText("Consultando…")
        self.job=Tarefa(fn,self);self.job.resultado.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()
    def detectar(self):
        if self.job or getattr(self.parent(),"busy",False):return
        if confirmar(self,"Solicitar nova detecção de hardware ao Windows?","Verificar"):
            def tarefa():
                run([SYS/"pnputil.exe","/scan-devices"],timeout=90);return consultar()
            self.executar(tarefa)
    def receber(self,r):
        if isinstance(r,Exception):self.dados=[];self.render();self.resumo.setText("Consulta indisponível: "+str(r));return
        self.dados=r;self.render()
    def fim(self):
        self.job.deleteLater();self.job=None;self.refresh.setEnabled(True);self.scan.setEnabled(True)
    def render(self,*_):
        self.tree.clear();self.detalhe.clear();grupos={};filtro=self.filtro.currentIndex();busca=self.busca.text().casefold()
        for i,d in enumerate(self.dados):
            classe=d.get("Classe") or "Unknown";titulo,ico=CATEGORIAS.get(classe,(str(classe),"monitor"))
            if filtro==1 and not problema(d) or filtro==2 and classe!="Unknown":continue
            if busca not in " ".join(str(x or "") for x in d.values()).casefold():continue
            if classe not in grupos:
                grupos[classe]=QTreeWidgetItem(self.tree,[titulo]);grupos[classe].setIcon(0,icone(ico))
            item=QTreeWidgetItem(grupos[classe],[str(d.get("Nome") or "Dispositivo desconhecido")+(" • Atenção" if problema(d) else "")])
            item.setIcon(0,icone("shield" if problema(d) else ico));item.setData(0,Qt.UserRole,i)
        self.tree.sortItems(0,Qt.AscendingOrder)
        if filtro or busca:self.tree.expandAll()
        ok=sum(d.get("Estado")=="OK" and not problema(d) for d in self.dados);falhas=sum(problema(d) for d in self.dados)
        self.resumo.setText(f"{len(self.dados)} dispositivos • {ok} OK • {falhas} com problema • {len(self.dados)-ok-falhas} não confirmados")
    def selecionar(self,item,*_):
        i=item.data(0,Qt.UserRole) if item else None
        self.detalhe.setPlainText("\n".join(f"{k}: {v if v is not None else 'Não informado'}" for k,v in self.dados[i].items()) if isinstance(i,int) else "Selecione um dispositivo.")
    def exportar(self):
        if not self.dados:return
        path,_=QFileDialog.getSaveFileName(self,"Exportar dispositivos","dispositivos.csv","CSV (*.csv)")
        if path:
            try:
                with open(path,"w",encoding="utf-8-sig",newline="") as f:
                    w=csv.writer(f);w.writerow(self.dados[0].keys())
                    for d in self.dados:
                        vals=[str(d.get(k) or "") for k in self.dados[0]]
                        w.writerow(["'"+v if v.startswith(("=","+","-","@","\t","\r")) else v for v in vals])
            except OSError as e:self.resumo.setText(str(e))
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,e):
        if self.job:e.ignore()
        else:super().closeEvent(e)
