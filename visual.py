"""Componentes visuais compartilhados, sem alterar as operações de manutenção."""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from componentes import label, box, button, painel
from sistema import DATA
from tema import CORES, ESPACO, estado_visual
import re
from idioma import tr
from pathlib import Path
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QPlainTextEdit, QDialogButtonBox, QFileDialog, QMessageBox, QFrame, QApplication)


# Mapeia o estado da operação para a cor semântica do tema.
def papel_estado(estado):
    """Classifica o estado sem depender do tema nem inventar sucesso."""
    s = str(estado).casefold()
    if s == "erro" or s == "falha":
        return "erro"
    if any(p in s for p in ("parcial", "interromp", "atenção", "sem reparo", "cancel", "necessário", "inconclusivo")):
        return "aviso"
    if s in ("executado", "salvo", "concluído", "relatório", "sistema íntegro", "reparo concluído"):
        return "sucesso"
    return "info"

def cor_estado(estado):
    """Cor semântica para células e outros componentes que recebem QColor."""
    return CORES[papel_estado(estado)]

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
    layout.setContentsMargins(ESPACO["dialogo_x"], ESPACO["dialogo_y"], ESPACO["dialogo_x"], ESPACO["dialogo_y"])
    layout.setSpacing(12)
    painel(layout,"Confirmar operação",acao,"shield")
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

def resumo_limpeza_visual(mensagem, detalhes):
    """Extrai somente campos conhecidos do relatório existente; preserva linhas não reconhecidas."""
    saldo=None;linhas=[]
    for linha in str(mensagem).splitlines():
        if not linha.strip():continue
        match=re.fullmatch(r"Espaço livre em (.+?) \(variação\): (.+?) \(variação não exclusiva da limpeza\)\.",linha)
        if match:
            saldo=(match[1],match[2]);continue
        titulo,sep,conteudo=linha.partition(": ")
        if not sep:
            linhas.append((linha,"","",""));continue
        estado,_,descricao=conteudo.partition(" — ")
        if titulo=="Arquivos revisados":
            m=re.fullmatch(r"Arquivos removidos: (\d+) • Tamanho lógico: (.+?)\.",descricao)
            if m:
                ignorados=re.search(r"(?m)^Ignorados por alteração, indisponibilidade ou uso: (\d+)\.",str(detalhes or ""))
                nota="Tamanho lógico: "+m[2]
                if ignorados:nota+=" · Ignorados: "+ignorados[1]
                linhas.append(("Arquivos removidos",estado,m[1],nota));continue
        if titulo=="Lixeira de todas as unidades":
            m=re.fullmatch(r"Redução estimada da Lixeira: (.+?) · (\d+) item\(ns\)\.",descricao)
            if m:
                linhas.append(("Lixeira",estado,m[1],m[2]+" item(ns) · redução estimada"));continue
        linhas.append((titulo,estado,"",descricao))
    return saldo,linhas


def render_resultado_limpeza(layout,mensagem,detalhes):
    """Exibe o saldo observado e as etapas separadamente, sem somar grandezas diferentes."""
    saldo,linhas=resumo_limpeza_visual(mensagem,detalhes)
    if saldo:
        card=box(layout)
        card.setContentsMargins(12,9,12,9);card.setSpacing(3)
        card.addWidget(texto("Variação do espaço livre em "+saldo[0],"sub"))
        card.addWidget(texto(saldo[1],"metric"))
        card.addWidget(texto("A variação pode incluir outras atividades do sistema.","sub"))
    for titulo,estado,valor,nota in linhas:
        card=box(layout);card.setContentsMargins(12,7,12,7);card.setSpacing(3)
        row=QHBoxLayout();card.addLayout(row)
        row.addWidget(texto(titulo,"section"),1)
        if estado:
            rotulo=texto(estado,"sub");estado_visual(rotulo,papel_estado(estado));row.addWidget(rotulo)
        if valor:card.addWidget(texto(valor,"metric"))
        if nota:card.addWidget(texto(nota,"sub"))

# Apresenta o estado final e os detalhes opcionais da operação.
def montar_resultado(parent, titulo, estado, mensagem, detalhes=None):
    """Constrói o diálogo para exibição e testes visuais, sem executar ações."""
    dlg=QDialog(parent)
    dlg.setWindowTitle(titulo)
    layout=QVBoxLayout(dlg)
    layout.setContentsMargins(20,18,20,18)
    limpeza=titulo==tr("Limpeza completa")
    painel(layout,titulo,"","clean" if limpeza else "activity")
    h=texto("Concluída parcialmente" if limpeza and estado=="Parcial" else estado,"section")
    estado_visual(h,papel_estado(estado))
    layout.addWidget(h)
    if limpeza:
        render_resultado_limpeza(layout,mensagem,detalhes)
        if estado=="Parcial":
            layout.addWidget(texto("Alguns itens não foram removidos ou consultados. Confira os detalhes.","sub"))
    else:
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
    dlg.resize(530 if limpeza else 490,dlg.sizeHint().height())
    return dlg


def resultado(parent,titulo,estado,mensagem,detalhes=None):
    """Abre o diálogo de resultado e libera o widget ao fechar."""
    dlg=montar_resultado(parent,titulo,estado,mensagem,detalhes)
    dlg.exec()
    dlg.deleteLater()


# Exibe texto de saída e oferece exportação somente quando solicitada.
def showtext(self, name, s, export=False):
    """Apresenta avisos simples e mantém relatórios extensos disponíveis sob demanda."""
    dlg = QDialog(self)
    dlg.setWindowTitle(tr(name))
    l = QVBoxLayout(dlg)
    painel(l,name,"","activity")
    s = str(s or "")
    sensivel = "wi-fi" in name.casefold() or "wifi" in name.casefold()
    longo = len(s)>300 or len(s.splitlines())>5
    if longo or sensivel:
        area = QPlainTextEdit()
        area.setReadOnly(True)
        area.setPlainText(s)
        if not sensivel:
            card=box(l)
            card.addWidget(texto("Relatório disponível. Consulte ou copie os detalhes técnicos.","sub"))
            def alternar_detalhes():
                """Expande ou recolhe o relatório, sem alterar seu conteúdo."""
                visivel=not area.isVisible();area.setVisible(visivel)
                alternar.setText(tr("Ocultar detalhes técnicos" if visivel else "Ver detalhes técnicos"))
            alternar=button("Ver detalhes técnicos",alternar_detalhes)
            l.addWidget(alternar)
        l.addWidget(area,1)
        area.setVisible(sensivel)
    else:
        card=box(l)
        aviso=texto(s or "Sem informações retornadas.")
        aviso.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card.addWidget(aviso)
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
                r"(?im)^\s*\d+\s+(?:erros?|avisos?|informaç(?:ão|ões)|errors?|warnings?|information)",
                s,
            )
            if summary:
                l.insertWidget(0, label("   •   ".join(summary), "heading"))
    bar.addWidget(button("Copiar", lambda: QApplication.clipboard().setText(s)))
    if export:
        bar.addWidget(button("Exportar TXT", save))
    bar.addStretch()
    bar.addWidget(button("Fechar", dlg.accept, style="blue"))
    dlg.resize(min(760, max(320, self.width()-40)), min(530, max(260, 155 + 19 * (s.count("\n") + len(s) // 70))))
    dlg.exec()
    dlg.deleteLater()

# Usa o diálogo de confirmação padronizado da interface.
def confirm(self, s, acao="Continuar"):
    return confirmar(self, s, acao)
