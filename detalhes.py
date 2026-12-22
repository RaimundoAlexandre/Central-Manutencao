"""Diálogos de análise do registro, hardware e cartões de detalhes."""
import datetime
import re
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QMessageBox, QScrollArea, QVBoxLayout, QWidget)
from componentes import label, box, button
from hardware import TelaHardware
from idioma import tr

# Explica o escopo e solicita autorização antes da análise do registro.
def iniciar_registro(self, nome):
    dlg = QDialog(self)
    dlg.setWindowTitle(tr(nome))
    layout = QVBoxLayout(dlg)
    layout.addWidget(label("Analisar registro do Windows", "heading"))
    info = label("Verifica referências de aplicativos, inicialização e desinstaladores. Nenhuma referência será removida sem sua confirmação.", "sub")
    info.setWordWrap(True); layout.addWidget(info)
    footer = QHBoxLayout(); footer.addStretch()
    footer.addWidget(button("Fechar", dlg.reject))
    footer.addWidget(button("Iniciar análise", dlg.accept, style="blue"))
    layout.addLayout(footer)
    dlg.resize(460, dlg.sizeHint().height())
    iniciar = dlg.exec() == QDialog.Accepted
    dlg.deleteLater()
    return iniciar

# Apresenta a quantidade de referências encontradas antes da etapa de revisão.
def resumo_registro(self, nome, invalidas, total, falhas):
    dlg = QDialog(self)
    dlg.setWindowTitle(tr(nome))
    layout = QVBoxLayout(dlg)
    layout.addWidget(label("Resultado da análise do registro", "heading"))
    layout.addWidget(label("Análise concluída em " + datetime.datetime.now().strftime("%d/%m/%Y às %H:%M:%S"), "sub"))
    if falhas:
        state, mensagem = "warning", "Análise parcial: algumas referências não puderam ser lidas."
    elif invalidas:
        state, mensagem = "warning", "Foram encontradas referências para revisão."
    else:
        state, mensagem = "success", "Nenhuma referência inválida encontrada nos critérios examinados."
    if not total and not invalidas:
        state, mensagem = "warning", "Nenhuma referência pôde ser examinada."
    resumo = label(mensagem, state); resumo.setWordWrap(True); layout.addWidget(resumo)
    row = QHBoxLayout(); layout.addLayout(row)
    for titulo, valor, estilo in (("Examinadas", total, "metric"), ("Possíveis erros", invalidas, "warning" if invalidas else "success"), ("Falhas de leitura", falhas, "warning" if falhas else "success")):
        card = box(row); card.addWidget(label(titulo, "sub")); card.addWidget(label(str(valor), estilo))
    nota = label("Escopo: caminhos de aplicativos, inicialização e desinstaladores. Nenhuma alteração foi feita.", "sub")
    nota.setWordWrap(True); layout.addWidget(nota)
    footer = QHBoxLayout(); footer.addStretch()
    if invalidas:
        footer.addWidget(button("Revisar referências", dlg.accept, style="blue"))
    footer.addWidget(button("Fechar", dlg.reject)); layout.addLayout(footer)
    dlg.resize(460, dlg.sizeHint().height())
    revisar = dlg.exec() == QDialog.Accepted and bool(invalidas)
    dlg.deleteLater()
    return revisar

# Abre a tela especializada de inventário do hardware.
def hardware_detalhes(self, componente):
    dlg = TelaHardware(self, componente)
    dlg.exec()
    dlg.deleteLater()

# Organiza os dados em cartões e oferece exportação mediante solicitação.
def mostrar_cartoes(self,nome,cartoes):
    dlg=QDialog(self)
    dlg.setWindowTitle(tr(nome))
    layout=QVBoxLayout(dlg)
    scroll=QScrollArea()
    scroll.setWidgetResizable(True)
    content=QWidget()
    hardware = nome == "Hardware"
    if hardware:
        header=QHBoxLayout()
        header.addWidget(label("Hardware","heading"))
        header.addStretch()
        header.addWidget(button("Ver detalhes completos",lambda: self.hardware_detalhes("Processador"),style="blue"))
        layout.addLayout(header)
    cards=QGridLayout(content) if hardware else QVBoxLayout(content)
    texto=[]
    for idx,(titulo, campos) in enumerate(cartoes):
        if hardware:
            frame=QFrame(); frame.setObjectName("card")
            card=QVBoxLayout(frame); card.setContentsMargins(13,11,13,11); card.setSpacing(7)
            cards.addWidget(frame,idx//2,idx%2)
        else:
            card=box(cards)
        h=label(titulo,"heading")
        h.setWordWrap(True)
        card.addWidget(h)
        texto.append(titulo)
        for k,v in campos.items():
            linha=QHBoxLayout()
            a=label(k,"sub"); a.setWordWrap(True)
            b=label(str(v)); b.setWordWrap(True); b.setTextInteractionFlags(Qt.TextSelectableByMouse)
            linha.addWidget(a,1); linha.addWidget(b,2)
            card.addLayout(linha)
            texto.append(f"{k}: {v}")
    if hardware:
        cards.setRowStretch((len(cartoes)+1)//2,1)
    else:
        cards.addStretch()
    scroll.setWidget(content)
    layout.addWidget(scroll)
    rodape=QHBoxLayout()
    rodape.addWidget(button("Copiar",lambda: QApplication.clipboard().setText("\n".join(texto))))
    def salvar():
        p,_=QFileDialog.getSaveFileName(dlg,"Salvar relatório",nome+".txt","Texto (*.txt)")
        if p:
            try: Path(p).write_text("\n".join(texto),encoding="utf-8-sig")
            except OSError as e: QMessageBox.warning(dlg,"Erro",str(e))
    rodape.addWidget(button("Exportar TXT",salvar))
    rodape.addStretch()
    rodape.addWidget(button("Fechar",dlg.accept,style="blue"))
    layout.addLayout(rodape)
    dlg.resize(min(1050 if hardware else 760,self.width()-40),min(590,self.height()-40))
    dlg.exec()
    dlg.deleteLater()

# Encaminha o resultado de inventário para a apresentação apropriada.
def details(self, r):
    titulos={"CPU":"Processador","GPU":"Placa de vídeo","RAM":"Memória RAM","Windows":"Sistema operacional"}
    campos = {"Windows": ("Edição", "Arquitetura", "Versão"),
              "CPU": ("Modelo", "Núcleos", "Processadores lógicos", "Frequência máxima")}
    cartoes = []
    for k, v in r.items():
        valor = str(v).replace("\\n", "\n")
        partes = valor.split(" | ")
        if k in campos and len(partes) == len(campos[k]):
            info = dict(zip(campos[k], partes))
        elif k == "GPU":
            info = {}
            placas = re.split(r", (?=[^,]+ \| driver )", valor)
            for idx, placa in enumerate(placas, 1):
                modelo, sep, driver = placa.partition(" | driver ")
                info[f"Adaptador {idx}"] = modelo
                if sep: info[f"Driver {idx}"] = driver
        elif k in ("RAM", "Discos", "Rede"):
            prefixo = {"RAM":"Módulo", "Discos":"Unidade", "Rede":"Adaptador"}[k]
            info = {f"{prefixo} {i+1}": v for i,v in enumerate(valor.split(", "))}
        else:
            info = {"Informações": valor}
        cartoes.append((titulos.get(k,k), info))
    self.mostrar_cartoes("Hardware", cartoes)
