"""Seleção de armazenamento para análise somente leitura, sem varredura ao abrir."""
import os
import psutil
from consultas_windows import consultar
from componentes import painel, cartao_grade, label, button, Job
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QScrollArea,QWidget,
    QGridLayout,QRadioButton,QButtonGroup,QProgressBar,QFileDialog,QSpinBox,QCheckBox)


def unidades():
    """Enumera montagens acessíveis; informação de mídia é opcional e não inferida."""
    try:info={str(d["DriveLetter"]).upper()+":":d for d in consultar("Otimizar discos")}
    except Exception:info={}
    items=[]
    for p in psutil.disk_partitions(all=False):
        if "remote" in p.opts.lower().split(","):continue
        try:u=psutil.disk_usage(p.mountpoint)
        except OSError:continue
        d=info.get(os.path.splitdrive(p.mountpoint)[0].upper(),{})
        items.append((p.mountpoint,d.get("FileSystemLabel") or "Unidade",d.get("MediaType") or p.fstype,u.total,u.free))
    return items


class TelaArmazenamento(QDialog):
    """Cartões de unidades dinâmicos e opções de análise em uma única janela."""
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("Analisar armazenamento");self.resize(850,485)
        self.pasta="";self.job=None;self.first=True
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Analisar armazenamento","Escolha uma unidade ou pasta para localizar arquivos grandes e duplicados.","disk")
        scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();content.setObjectName("scrollBody")
        self.grid=QGridLayout(content);self.grid.setSpacing(10);scroll.setWidget(content);l.addWidget(scroll,1)
        self.group=QButtonGroup(self)
        self.group.buttonClicked.connect(self.estado)
        row=QHBoxLayout();self.folder=QRadioButton("Pasta específica");self.group.addButton(self.folder);row.addWidget(self.folder)
        row.addWidget(button("Escolher pasta",self.escolher,"file"));self.path=label("Nenhuma pasta selecionada","sub");self.path.setWordWrap(True);row.addWidget(self.path,1);l.addLayout(row)
        row=QHBoxLayout();row.addWidget(label("Arquivos grandes a partir de"));self.limite=QSpinBox();self.limite.setRange(1,1000000);self.limite.setValue(100);self.limite.setSuffix(" MiB");row.addWidget(self.limite)
        self.duplicados=QCheckBox("Procurar duplicados (mais demorado)");row.addWidget(self.duplicados);row.addStretch();l.addLayout(row)
        self.status=label("Consultando unidades…","sub");l.addWidget(self.status)
        row=QHBoxLayout();row.addStretch();row.addWidget(button("Cancelar",self.reject));self.iniciar=button("Iniciar análise",self.accept,"search","blue");row.addWidget(self.iniciar);l.addLayout(row);self.estado()

    def showEvent(self,event):
        super().showEvent(event)
        if self.first:
            self.first=False;self.job=Job(unidades,self);self.job.result.connect(self.receber);self.job.finished.connect(self.fim);self.job.start()

    def receber(self,result):
        """Preenche todos os volumes encontrados, sem selecionar automaticamente."""
        if isinstance(result,Exception):self.status.setText("Não foi possível consultar as unidades.");return
        for i,(path,nome,media,total,livre) in enumerate(result):
            card=cartao_grade(self.grid,i,f"{nome} ({path})","disk")
            radio=QRadioButton("Selecionar unidade");radio.setProperty("path",path);self.group.addButton(radio);card.addWidget(radio)
            card.addWidget(label(str(media),"sub"))
            if total>0 and 0<=livre<=total:
                b=QProgressBar();b.setRange(0,100);b.setValue(round(100*(total-livre)/total));card.addWidget(b)
                card.addWidget(label(f"{(total-livre)/2**30:.1f} GiB usados • {livre/2**30:.1f} GiB livres","sub"))
                card.addWidget(label(f"Capacidade: {total/2**30:.1f} GiB","sub"))
        self.grid.setRowStretch((len(result)+1)//2,1);self.status.setText(f"{len(result)} unidade(s) encontrada(s)")
        self.estado()

    def fim(self):
        self.job.deleteLater();self.job=None;self.estado()

    def escolher(self):
        """Seleciona caminho sem iniciar tarefa."""
        p=QFileDialog.getExistingDirectory(self,"Escolher pasta")
        if p:self.pasta=p;self.path.setText(p);self.folder.setChecked(True);self.estado()

    def selecao(self):
        b=self.group.checkedButton()
        return (self.pasta if b is self.folder else b.property("path") if b else "",self.limite.value(),self.duplicados.isChecked())

    def estado(self,*_):
        self.iniciar.setEnabled(bool(self.selecao()[0]) and self.job is None)

    def reject(self):
        if self.job is None:super().reject()

    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)
