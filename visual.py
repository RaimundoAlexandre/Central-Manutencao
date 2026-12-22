"""Componentes visuais compartilhados, sem alterar as operações de manutenção."""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from componentes import label, box, button
from sistema import DATA
from tema import CORES
import re
from idioma import tr
from pathlib import Path
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QPlainTextEdit, QDialogButtonBox, QFileDialog, QMessageBox, QFrame, QApplication)


# Mapeia o estado da operação para a cor semântica do tema.
def cor_estado(estado):
    s = str(estado).casefold()
    if s == "erro" or s == "falha":
        return CORES["erro"]
    if any(p in s for p in ("parcial", "interromp", "atenção", "sem reparo", "cancel", "necessário", "inconclusivo")):
        return CORES["aviso"]
    if s in ("executado", "salvo", "concluído", "relatório", "sistema íntegro", "reparo concluído"):
        return CORES["sucesso"]
    return CORES["info"]

# Prepara rótulos de texto com estilo padronizado.
def texto(s, nome=""):
    lbl = QLabel(tr(s))
    lbl.setObjectName(nome)
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.PlainText)
    return lbl

# Exibe uma confirmação explícita para operações que exigem autorização.
def confirmar(parent, mensagem, acao="Continuar"):
    dlg = QDialog(parent)
    dlg.setWindowTitle("WinOptimus • " + tr("Confirmar operação"))
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    layout.addWidget(texto("Confirmar operação", "heading"))
    layout.addWidget(texto(acao,"section"))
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
    ok.setObjectName("danger" if any(v in acao.casefold() for v in ("excluir","formatar","desinstalar","apagar")) else "blue")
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

# Apresenta o estado final e os detalhes opcionais da operação.
def resultado(parent, titulo, estado, mensagem, detalhes=None):
    dlg=QDialog(parent)
    dlg.setWindowTitle(titulo)
    layout=QVBoxLayout(dlg)
    layout.setContentsMargins(20,18,20,18)
    h=texto(estado,"heading")
    h.setStyleSheet("color:"+cor_estado(estado))
    layout.addWidget(texto(titulo,"section"))
    layout.addWidget(h)
    card=QFrame();card.setObjectName("card");body=QVBoxLayout(card)
    body.addWidget(texto(mensagem))
    layout.addWidget(card)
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
    footer=QHBoxLayout()
    export=QPushButton(tr("Exportar TXT"))
    def salvar():
        path,_=QFileDialog.getSaveFileName(dlg,"Salvar relatório","WinOptimus.txt","Texto (*.txt)")
        if path:
            try:Path(path).write_text(f"{titulo}\n{estado}\n\n{mensagem}\n\n{detalhes or ''}",encoding="utf-8-sig")
            except OSError as exc:QMessageBox.warning(dlg,"Erro",str(exc))
    export.clicked.connect(salvar);footer.addWidget(export)
    copiar=QPushButton(tr("Copiar"));copiar.clicked.connect(lambda:QApplication.clipboard().setText(f"{titulo}\n{estado}\n\n{mensagem}\n\n{detalhes or ''}"));footer.addWidget(copiar);footer.addStretch()
    b=QPushButton(tr("Fechar"));b.setObjectName("blue");b.clicked.connect(dlg.accept)
    footer.addWidget(b);layout.addLayout(footer)
    dlg.resize(490,dlg.sizeHint().height())
    dlg.exec()
    dlg.deleteLater()


# Exibe texto de saída e oferece exportação somente quando solicitada.
def showtext(self, name, s, export=False):
    dlg = QDialog(self)
    dlg.setWindowTitle(tr(name))
    l = QVBoxLayout(dlg)
    area = QPlainTextEdit()
    area.setReadOnly(True)
    area.setPlainText(s)
    l.addWidget(area)
    bar = box(l, True, "")

    def save():
        p, _ = QFileDialog.getSaveFileName(
            dlg, "Salvar relatório", "Armazenamento.txt" if name == "Analisar armazenamento" else "Hardware.txt", "Texto (*.txt)"
        )
        if p:
            try:
                Path(p).write_text(s, encoding="utf-8-sig")
            except OSError as e:
                QMessageBox.warning(dlg, "Erro", str(e))

    if (
        name == "Diagnóstico energético"
        and s.splitlines()
        and s.splitlines()[-1].lower().endswith(".html")
    ):
        dest = Path(s.splitlines()[-1])
        if dest.parent == DATA and dest.is_file():
            bar.addWidget(
                button(
                    "Abrir relatório",
                    lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(dest))),
                )
            )
            summary = re.findall(
                r"(?im)^\\s*\\d+\\s+(?:erros?|avisos?|informaç(?:ão|ões)|errors?|warnings?|information)",
                s,
            )
            if summary:
                l.insertWidget(0, label("   •   ".join(summary), "heading"))
    bar.addWidget(button("Copiar", lambda: QApplication.clipboard().setText(s)))
    if export:
        bar.addWidget(button("Exportar TXT", save))
    bar.addStretch()
    bar.addWidget(button("Fechar", dlg.accept, style="blue"))
    dlg.resize(min(760, self.width()-40), min(530, max(260, 155 + 19 * (s.count("\n") + len(s) // 70))))
    dlg.exec()

# Usa o diálogo de confirmação padronizado da interface.
def confirm(self, s, acao="Continuar"):
    return confirmar(self, s, acao)
