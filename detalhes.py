"""Diálogos de análise do registro, hardware e cartões de detalhes."""
import datetime
import re
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QMessageBox, QScrollArea, QVBoxLayout, QWidget, QSizePolicy)
from componentes import label, box, button,painel,cartao_grade,IconeLabel,area_interna,barra_progresso
from hardware import TelaHardware
from idioma import tr
from ilustracoes import ilustracao

# Explica o escopo e solicita autorização antes da análise do registro.
def iniciar_registro(self, nome):
    dlg = QDialog(self)
    dlg.setWindowTitle(tr(nome))
    layout = QVBoxLayout(dlg)
    painel(layout,"Analisar registro do Windows","Consulta conservadora, sem alteração automática.","shield")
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
    painel(layout,"Resultado da análise do registro","","history")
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

def capacidade_ram(campos):
    """Soma somente módulos de capacidade conhecida; nunca apresenta soma parcial como total."""
    valores=list(campos.values())
    if not valores:return "Não disponível"
    if len(valores)==1 and re.fullmatch(r"[0-9.,]+ GiB",valores[0]):return valores[0]
    capacidades=[re.match(r"^([0-9]+(?:[.,][0-9]+)?) GB(?: |$)",v) for v in valores]
    if not all(capacidades):return "Capacidade não confirmada"
    total=sum(float(m.group(1).replace(",",".")) for m in capacidades)
    return f"{total:g} GB • {len(valores)} módulo(s)"


def montar_resumo_hardware(grid,cartoes,largura,volumes=()):
    """Visão fiel à proposta: dois cartões principais e grade de componentes."""
    dados=dict(cartoes)
    volume_widgets=[]
    colunas=3 if largura>=840 else 2
    icones={"Processador":"cpu","Placa de vídeo":"monitor","Memória RAM":"cpu","Discos":"disk","Rede":"network","Placa-mãe":"settings","BIOS":"settings"}

    def construir(titulo,campos,icone,linha,coluna,span=1,arte=None):
        frame=QFrame();frame.setObjectName("card");frame.setProperty("heroRedesign",bool(arte))
        frame.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        corpo=QHBoxLayout(frame);corpo.setContentsMargins(12,10,12,10);corpo.setSpacing(12)
        if arte:
            corpo.addWidget(ilustracao(arte,184 if arte=="pc" and largura>=840 else 128 if arte=="pc" else 60,138 if arte=="pc" and largura>=840 else 101 if arte=="pc" else 60),0,Qt.AlignVCenter)
        else:
            corpo.addWidget(IconeLabel(icone,24,"actionIcon",36,acento="turquesa" if titulo=="Memória RAM" else "azul"),0,Qt.AlignVCenter)
        coluna_texto=QVBoxLayout();coluna_texto.setSpacing(4);corpo.addLayout(coluna_texto,1)
        coluna_texto.addStretch()
        h=label(titulo,"heading" if arte else "section");h.setWordWrap(True);h.setMinimumWidth(0);coluna_texto.addWidget(h)
        for i,(chave,valor) in enumerate(campos.items()):
            valor=str(valor or "Não disponível")
            t=label(valor if chave in ("Modelo","Edição","Resumo","Total","Informações") or (chave.startswith(("Adaptador ","Unidade ")) and len(campos)<=2) else f"{chave}: {valor}","actionTitle" if i==0 else "sub")
            t.setWordWrap(True);t.setMinimumWidth(0);t.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            t.setTextInteractionFlags(Qt.TextSelectableByMouse);t.setToolTip(valor);coluna_texto.addWidget(t)
        if not campos:coluna_texto.addWidget(label("Não disponível","sub"))
        if titulo=="Armazenamento":
            b=barra_progresso(7,False,False);coluna_texto.addWidget(b)
            t=label("","sub");t.setWordWrap(True);coluna_texto.addWidget(t)
            volume_widgets.extend((b,t));atualizar_ocupacao(volume_widgets,volumes)
        coluna_texto.addStretch()
        frame.setMinimumHeight(156 if arte and largura>=840 else 128 if arte else 104)
        grid.addWidget(frame,linha,coluna,1,span)
        return frame

    cpu=next(iter(dados.get("Processador",{}).values()),"Não disponível")
    gpu=next(iter(dados.get("Placa de vídeo",{}).values()),"Não disponível")
    ram=capacidade_ram(dados.get("Memória RAM",{}))
    discos=" • ".join(dados.get("Discos",{}).values())
    resumo={"Modelo":cpu,"Placa de vídeo":gpu,"Memória RAM":ram}
    if discos:resumo["Armazenamento"]=discos
    construir("Meu computador",resumo,"monitor",0,0,colunas-1,arte="pc")
    windows=dados.get("Sistema operacional",{})
    construir(windows.get("Edição") or "Windows",{k:v for k,v in windows.items() if k!="Edição"},"monitor",0,colunas-1,arte="windows")
    ordem=("Processador","Placa de vídeo","Memória RAM","Placa-mãe","Discos","Rede")
    outros=[(k,dados.get(k,{})) for k in ordem]+[(k,v) for k,v in cartoes if k not in (*ordem,"Sistema operacional","BIOS")]
    for i,(titulo,campos) in enumerate(outros):
        if titulo=="Memória RAM":campos={"Total":ram,**campos}
        if titulo=="Placa-mãe":campos={**campos,**{"BIOS"+(" · "+k if k!="Informações" else ""):v for k,v in dados.get("BIOS",{}).items()}}
        construir("Armazenamento" if titulo=="Discos" else titulo,campos,icones.get(titulo,"settings"),1+i//colunas,i%colunas)
    for i in range(colunas):grid.setColumnStretch(i,1)
    for linha in range(1+(len(outros)+colunas-1)//colunas):grid.setRowStretch(linha,1)
    return volume_widgets


def atualizar_ocupacao(widgets,volumes):
    """Exibe agregado lógico dos volumes fixos, não ocupação de disco físico."""
    if not widgets:return
    validos=[(n,t,f) for n,t,f in volumes if type(t) is int and type(f) is int and t>0 and 0<=f<=t]
    total=sum(t for _,t,_ in validos);livre=sum(f for _,_,f in validos)
    b,t=widgets
    b.setVisible(bool(total));t.setVisible(bool(total))
    if total:
        b.setValue(round(100*(total-livre)/total))
        t.setText(f"Volumes fixos: {(total-livre)/2**30:.1f} de {total/2**30:.1f} GiB usados")


# Organiza os dados em cartões e oferece exportação mediante solicitação.
def mostrar_cartoes(self,nome,cartoes):
    dlg=QDialog(self)
    dlg.setWindowTitle(tr(nome))
    layout=QVBoxLayout(dlg)
    scroll=QScrollArea()
    scroll.setWidgetResizable(True)
    content=QWidget();content.setObjectName("scrollBody")
    hardware = nome == "Hardware"
    if hardware:
        dlg.setProperty("visualModerno",True)
        header=QHBoxLayout()
        titulo=QVBoxLayout();painel(titulo,"Hardware","Resumo do inventário do computador.","cpu");header.addLayout(titulo,1)
        header.addStretch()
        header.addWidget(button("Relatório completo",lambda: self.hardware_detalhes("Processador"),style="blue"))
        layout.addLayout(header)
    discos=nome=="Saúde dos discos"
    if discos:painel(layout,nome,"Informações reportadas pelo controlador; não garantem ausência de falha futura.","disk")
    cards=QGridLayout(content) if hardware or discos else QVBoxLayout(content)
    texto=[]
    if hardware:
        montar_resumo_hardware(cards,cartoes,min(1050,self.width()-40)-40)
        for titulo,campos in cartoes:
            texto.append(titulo)
            texto.extend(f"{k}: {v}" for k,v in campos.items())
    for idx,(titulo, campos) in enumerate(cartoes if not hardware else ()):
        if discos:card=cartao_grade(cards,idx,titulo,"disk")
        else:
            card=box(cards)
            h=label(titulo,"heading");h.setWordWrap(True);card.addWidget(h)
        texto.append(titulo)
        for k,v in campos.items():
            linha=QHBoxLayout()
            a=label(k,"sub"); a.setWordWrap(True)
            b=label(str(v)); b.setWordWrap(True); b.setTextInteractionFlags(Qt.TextSelectableByMouse)
            linha.addWidget(a,1); linha.addWidget(b,2)
            card.addLayout(linha)
            texto.append(f"{k}: {v}")
    if discos:
        cards.setRowStretch((len(cartoes)+1)//2,1)
    elif not hardware:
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
    dlg.resize(min(1050 if hardware or discos else 760,self.width()-40),min(590,self.height()-40))
    dlg.exec()
    dlg.deleteLater()

# Encaminha o resultado de inventário para a apresentação apropriada.
def cartoes_hardware(r):
    """Converte apenas dados retornados pelo inventário, preservando todos os campos."""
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
    return cartoes


def details(self,r):
    """Abre o relatório de hardware existente usando a mesma apresentação."""
    self.mostrar_cartoes("Hardware",cartoes_hardware(r))


class PainelHardwareResumo(QWidget):
    """Visão geral na página Sistema, usando o inventário já consultado pelo Início."""

    def __init__(self,janela):
        super().__init__(janela)
        self.dados={};self.volumes=();self.volume_widgets=[];self.colunas=0;self.largura=0
        l=QVBoxLayout(self);l.setContentsMargins(6,6,6,6);l.setSpacing(7)
        topo=QHBoxLayout();l.addLayout(topo)
        self.estado=label("Aguardando inventário do computador.","sub");self.estado.setWordWrap(True);topo.addWidget(self.estado,1)
        self.btn_relatorio=button("Relatório completo",lambda:janela.hardware_detalhes("Processador"),"cpu","blue")
        topo.addWidget(self.btn_relatorio)
        corpo=QWidget();self.grid=QGridLayout(corpo);self.grid.setContentsMargins(0,0,4,0);self.grid.setSpacing(8)
        l.addWidget(area_interna(corpo),1)
        self.reflow(650)

    def receber(self,dados):
        """Atualiza o resumo quando a consulta original termina, sem iniciar nova leitura."""
        self.dados=dados if isinstance(dados,dict) else {}
        self.estado.setText("Inventário informado pelo Windows." if self.dados and not self.dados.get("Consulta parcial") else "Inventário parcial ou indisponível." if self.dados else "Aguardando inventário do computador.")
        self.render()

    def receber_volumes(self,volumes):
        """Aproveita a leitura existente; atualiza a barra sem reconstruir a grade."""
        atuais=tuple(volumes)
        if atuais!=self.volumes:
            self.volumes=atuais;atualizar_ocupacao(self.volume_widgets,atuais)

    def reflow(self,largura):
        """Reconstrói a grade apenas ao mudar entre duas e três colunas."""
        self.largura=largura
        colunas=3 if largura>=840 else 2
        if colunas!=self.colunas:
            self.colunas=colunas;self.render()

    def render(self):
        """Preserva todos os componentes, com ausências explícitas e sem dados inventados."""
        while self.grid.count():
            item=self.grid.takeAt(0)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        for i in range(self.grid.columnCount()):self.grid.setColumnStretch(i,0)
        for i in range(self.grid.rowCount()):self.grid.setRowStretch(i,0)
        cartoes=cartoes_hardware(self.dados)
        conhecidos={k for k,_ in cartoes}
        cartoes.extend((k,{}) for k in ("Processador","Placa de vídeo","Memória RAM","Placa-mãe","Discos","Rede") if k not in conhecidos)
        self.volume_widgets=montar_resumo_hardware(self.grid,cartoes,self.largura,self.volumes)
