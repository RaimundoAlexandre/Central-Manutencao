"""Componentes visuais compartilhados, sem alterar as operações de manutenção."""
from PySide6.QtCore import Qt
from idioma import tr
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QPlainTextEdit, QDialogButtonBox)

CORES = {"sucesso": "#82d9bb", "aviso": "#f3c479", "erro": "#fa8484", "info": "#91bdf9"}

def cor_estado(estado):
    s = str(estado).casefold()
    if s == "erro" or s == "falha":
        return CORES["erro"]
    if any(p in s for p in ("parcial", "interromp", "atenção", "sem reparo", "cancel", "necessário", "inconclusivo")):
        return CORES["aviso"]
    if s in ("executado", "salvo", "concluído", "iniciado", "solicitado", "relatório", "sistema íntegro", "reparo concluído"):
        return CORES["sucesso"]
    return CORES["info"]

def texto(s, nome=""):
    lbl = QLabel(tr(s))
    lbl.setObjectName(nome)
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.PlainText)
    return lbl

def confirmar(parent, mensagem, acao="Continuar"):
    dlg = QDialog(parent)
    dlg.setWindowTitle("WinOptimus • " + tr("Confirmar operação"))
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    layout.addWidget(texto("Confirmar operação", "heading"))
    aviso = texto("Revise a ação antes de continuar.", "warning")
    layout.addWidget(aviso)
    if len(mensagem) > 420 or mensagem.count("\n") > 6:
        titulo, sep, resto = mensagem.partition("\n\n")
        if sep and len(titulo) <= 260:
            layout.addWidget(texto(titulo))
            mensagem = resto
        detalhes = QPlainTextEdit()
        detalhes.setPlainText(mensagem)
        detalhes.setReadOnly(True)
        detalhes.setMinimumHeight(135)
        layout.addWidget(detalhes)
    else:
        layout.addWidget(texto(mensagem))
    botoes = QDialogButtonBox()
    ok = botoes.addButton(tr(acao), QDialogButtonBox.AcceptRole)
    ok.setObjectName("danger" if "excluir" in acao.casefold() else "blue")
    cancel = botoes.addButton(tr("Cancelar"), QDialogButtonBox.RejectRole)
    cancel.setDefault(True)
    ok.setAutoDefault(False)
    botoes.accepted.connect(dlg.accept)
    botoes.rejected.connect(dlg.reject)
    layout.addWidget(botoes)
    dlg.resize(490, dlg.sizeHint().height())
    resultado = dlg.exec() == QDialog.Accepted
    dlg.deleteLater()
    return resultado

def resultado(parent, titulo, estado, mensagem, detalhes=None):
    dlg=QDialog(parent)
    dlg.setWindowTitle(titulo)
    layout=QVBoxLayout(dlg)
    layout.setContentsMargins(20,18,20,18)
    h=texto(estado if estado not in ("Executado","Concluído") else "Concluído com sucesso","heading")
    h.setStyleSheet("color:"+cor_estado(estado))
    layout.addWidget(h)
    layout.addWidget(texto(mensagem))
    if detalhes:
        area=QPlainTextEdit()
        area.setReadOnly(True);area.setPlainText(str(detalhes));area.hide()
        bt=QPushButton("Ver detalhes técnicos")
        def toggle():
            area.setVisible(not area.isVisible())
            bt.setText("Ocultar detalhes técnicos" if area.isVisible() else "Ver detalhes técnicos")
            dlg.adjustSize()
        bt.clicked.connect(toggle)
        layout.addWidget(bt);layout.addWidget(area)
    b=QPushButton(tr("Fechar"));b.setObjectName("blue");b.clicked.connect(dlg.accept)
    layout.addWidget(b,0,Qt.AlignRight)
    dlg.resize(370,dlg.sizeHint().height())
    dlg.exec()
    dlg.deleteLater()
