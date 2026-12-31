"""Uma única janela para escolher, acompanhar e revisar a desinstalação."""
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QRadioButton,QListWidget,QListWidgetItem,QAbstractItemView
from componentes import painel,button,label,barra_progresso
from desempenho import Tarefa
from residuos import identidade_pasta
from desinstalacao import desinstalar_alvos,limpar_residuos
from time import monotonic

class JanelaDesinstalacao(QDialog):
    """Mantém a revisão na mesma janela; não permite interromper processo em curso."""
    def __init__(self,parent,alvos):
        super().__init__(parent);self.alvos=alvos;self.job=None;self.alterado=False
        self.setWindowTitle("Desinstalar aplicativos");self.resize(620,360)
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Desinstalar aplicativos","Escolha como deseja remover os programas selecionados.","clean")
        self.lista=QListWidget();self.lista.setSelectionMode(QAbstractItemView.NoSelection);self.lista.setWordWrap(True)
        for registro,_ in alvos:self.lista.addItem(registro["DisplayName"])
        l.addWidget(self.lista,1)
        self.normal=QRadioButton("Desinstalação normal");self.normal.setChecked(True)
        self.profunda=QRadioButton("Desinstalação profunda • revisar resíduos depois")
        l.addWidget(self.normal);l.addWidget(self.profunda)
        self.nota=label("Usa o desinstalador oficial. Na opção profunda, configurações e pastas identificadas serão apresentadas antes de remover.","sub")
        self.nota.setWordWrap(True);l.addWidget(self.nota)
        self.tempo=label("","sub");self.tempo.hide();l.addWidget(self.tempo)
        self.progresso=barra_progresso();self.progresso.setRange(0,0);self.progresso.hide();l.addWidget(self.progresso)
        row=QHBoxLayout();l.addLayout(row);row.addStretch()
        self.cancelar=button("Cancelar",self.reject);row.addWidget(self.cancelar)
        self.acao=button("Desinstalar",self.iniciar,style="danger");row.addWidget(self.acao)
        self.timer=QTimer(self);self.timer.timeout.connect(self.atualizar_tempo)
    def atualizar_tempo(self):
        """Exibe tempo real, sem inventar porcentagens."""
        self.tempo.setText(f"Em andamento • {int(monotonic()-self.inicio)} s")
    def trabalhar(self,fn,receber):
        """Executa fora da interface e impede fechamento durante alterações."""
        self.acao.setEnabled(False);self.cancelar.setEnabled(False);self.lista.setEnabled(False)
        self.progresso.show();self.tempo.show();self.inicio=monotonic();self.atualizar_tempo();self.timer.start(1000)
        self.job=Tarefa(fn,self);self.job.resultado.connect(receber,Qt.QueuedConnection);self.job.finished.connect(self.fim);self.job.start()
    def fim(self):
        self.job.deleteLater();self.job=None;self.timer.stop();self.tempo.hide();self.progresso.hide()
        self.cancelar.setEnabled(True);self.lista.setEnabled(True)
        if getattr(self,"revisando",False):self.selecao()
    def iniciar(self):
        if self.job:return
        profunda=self.profunda.isChecked();self.modo_profundo=profunda;self.normal.hide();self.profunda.hide()
        self.alterado=True;self.nota.setText("Aguarde o desinstalador oficial terminar. Confirme nele, se solicitado.")
        self.trabalhar(lambda:desinstalar_alvos(self.alvos,profunda),self.receber)
    def receber(self,r):
        """Mostra resultado e, quando há candidatos, transforma a janela em revisão."""
        self.lista.clear();self.cancelar.setText("Fechar")
        if isinstance(r,Exception):
            self.nota.setText("Não foi possível concluir.");self.lista.addItem(str(r));self.acao.hide();return
        mensagens,self.registros,itens,tamanhos,self.chaves=r
        self.nota.setText("\n".join(mensagens))
        self.itens=itens;self.identidades={str(p):identidade_pasta(p) for _,p in itens}
        if not itens and not self.chaves:
            self.acao.hide()
            # O resultado fica na lista, não escondido em um rodapé de uma janela vazia.
            for mensagem in mensagens:
                item=QListWidgetItem(mensagem);item.setToolTip(mensagem);self.lista.addItem(item)
            texto=f"{len(self.registros)} de {len(self.alvos)} remoções confirmadas pelo inventário."
            if self.modo_profundo:
                if not self.registros:texto+=" Análise de resíduos não executada: remoção não confirmada."
                elif any(m.startswith("Análise incompleta:") for m in mensagens):texto+=" Análise de resíduos incompleta."
                else:texto+=" Nenhum resíduo elegível identificado nos aplicativos confirmados."
            self.nota.setText(texto)
            return
        self.revisando=True;self.resize(740,460)
        self.nota.setText(self.nota.text()+"\nMarque apenas o que deseja remover. Pastas vão à Lixeira; chaves recebem backup. Componentes compartilhados e não confirmados são preservados.")
        for nome,p in itens:
            item=QListWidgetItem("Pasta • "+str(p));item.setToolTip(str(p))
            if self.identidades[str(p)] is not None:
                item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Unchecked)
            self.lista.addItem(item)
        for chave,*_ in self.chaves:
            item=QListWidgetItem("Registro • "+chave);item.setToolTip(chave)
            item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Unchecked);self.lista.addItem(item)
        self.acao.setText("Remover selecionados");self.acao.clicked.disconnect();self.acao.clicked.connect(self.limpar)
        self.lista.itemChanged.connect(self.selecao)
    def selecao(self,*_):
        self.acao.setEnabled(not self.job and any(self.lista.item(i).checkState()==Qt.Checked for i in range(self.lista.count())))
    def limpar(self):
        if self.job:return
        n=len(self.itens)
        pastas=[x for i,x in enumerate(self.itens) if self.lista.item(i).checkState()==Qt.Checked]
        chaves=[x for i,x in enumerate(self.chaves,n) if self.lista.item(i).checkState()==Qt.Checked]
        if not pastas and not chaves:return
        self.revisando=False
        self.trabalhar(lambda:limpar_residuos(self.registros,pastas,self.identidades,chaves),self.resultado_limpeza)
    def resultado_limpeza(self,r):
        self.lista.clear()
        relato=str(r) if isinstance(r,Exception) else r[0]+" • "+r[1]
        for linha in relato.splitlines():
            item=QListWidgetItem(linha);item.setToolTip(linha);self.lista.addItem(item)
        self.nota.setText("Revisão de resíduos concluída." if not isinstance(r,Exception) and r[0]=="Concluído" else "Consulte o resultado da revisão de resíduos.")
        self.acao.hide()
    def reject(self):
        if not self.job:super().reject()
    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)
