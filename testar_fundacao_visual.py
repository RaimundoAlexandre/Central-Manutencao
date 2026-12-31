"""Teste da fundação visual com widgets reais, sem executar ações do Windows."""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if os.name == "nt" else "offscreen")
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,
    QCheckBox,QRadioButton,QLineEdit,QListWidget,QListWidgetItem,QTabWidget,
    QDialogButtonBox)
from componentes import (box,button,label,painel,cartao_grade,configurar_grade,
    barra_progresso,IconeLabel,Curve,Gauge)
from dicas import icone_acao
from sistema import ACTIONS
from tema import aplicar_tema,folha,CORES,PALETAS,estado_visual
from visual import confirmar,cor_estado,montar_resultado,resumo_limpeza_visual


def captura(widget, destino):
    """Guarda a aparência renderizada em tamanho real para inspeção."""
    widget.show()
    app.processEvents()
    assert widget.grab().save(str(destino)), destino


def contraste(a,b):
    """Contraste WCAG de duas cores opacas."""
    def luminancia(hexadecimal):
        rgb=[int(hexadecimal[i:i+2],16)/255 for i in (1,3,5)]
        rgb=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in rgb]
        return sum(x*y for x,y in zip(rgb,(.2126,.7152,.0722)))
    x,y=sorted((luminancia(a),luminancia(b)))
    return (y+.05)/(x+.05)


app=QApplication([])
app.setStyle("Fusion")
out=Path(os.environ.get("WINOPTIMUS_CAPTURAS_FUNDACAO","capturas-fundacao"))
out.mkdir(parents=True,exist_ok=True)
for nome in ACTIONS:
    assert (Path(__file__).parent/"icones"/(icone_acao(nome,5)+".svg")).is_file(), nome

w=QWidget();w.setObjectName("root");w.resize(1280,720)
l=QVBoxLayout(w);l.setContentsMargins(20,18,20,18)
painel(l,"Fundação visual • WinOptimus","Prévia técnica de componentes reais (dados de teste)","settings")
grid=QGridLayout();l.addLayout(grid,1)
a=cartao_grade(grid,0,"Controles e estados","shield")
rotulo=label("Verificação concluída","section");estado_visual(rotulo,"sucesso");a.addWidget(rotulo)
a.addWidget(label("Resultado parcial","warning"));a.addWidget(label("Falha ao consultar","error"))
busca=QLineEdit();busca.setPlaceholderText("Pesquisar ferramentas…");a.addWidget(busca)
check=QCheckBox("Selecionado");check.setChecked(True);a.addWidget(check)
mixed=QCheckBox("Seleção parcial");mixed.setTristate(True);mixed.setCheckState(Qt.PartiallyChecked);a.addWidget(mixed)
radio=QRadioButton("Unidade selecionada");radio.setChecked(True);a.addWidget(radio)
v=cartao_grade(grid,1,"Monitoramento e andamento","activity")
row=QHBoxLayout();v.addLayout(row);g=Gauge();g.set_value(64);row.addWidget(g);curve=Curve()
for n in (30,50,42,64,55,72,63):curve.append(n)
row.addWidget(curve,1)
progress=barra_progresso(20);progress.setValue(64);v.addWidget(progress)
wait=barra_progresso(16,indeterminado=True,texto=False);v.addWidget(wait)
v.addWidget(label("Etapa em andamento • sem percentual disponível","sub"))
v.addStretch()
b=cartao_grade(grid,2,"Seleção de aplicativos","package")
lista=QListWidget();configurar_grade(lista)
for i,nome in enumerate(("Aplicativo A","Aplicativo B","Aplicativo C","Aplicativo D")):
    item=QListWidgetItem(nome);item.setFlags(item.flags()|Qt.ItemIsUserCheckable)
    item.setCheckState(Qt.Checked if i==0 else Qt.Unchecked);lista.addItem(item)
b.addWidget(lista)
c=cartao_grade(grid,3,"Ações e navegação","clean")
tabs=QTabWidget();tabs.addTab(label("Consulta sem alterações"),"Consulta");tabs.addTab(label("Operação explícita"),"Ações");c.addWidget(tabs)
clicados=[];acao=button("Iniciar",lambda:clicados.append(True),"refresh","blue");c.addWidget(acao)
desativado=button("Indisponível",lambda:clicados.append(False),None,"blue");desativado.setEnabled(False);c.addWidget(desativado)
perigo=button("Excluir seleção",lambda:None,None,"danger");c.addWidget(perigo)
ico=IconeLabel("settings",28,"actionIcon",44);c.addWidget(ico)
imagens=[]
for tema,p in PALETAS.items():
    aplicar_tema(app,tema)
    assert "@" not in folha(tema) and CORES["sucesso"]==p["sucesso"]
    for cor in ("texto","secundario","sucesso","aviso","erro","info"):
        assert contraste(p[cor],p["cartao"])>=4.5,(tema,cor)
    assert contraste(p["botao_texto"],p["primario"])>=4.5
    assert contraste(p["icone"],p["icone_fundo"])>=3
    captura(w,out/f"componentes-{tema}.png")
    exemplo=("Espaço livre em C: (variação): +458.39 MiB (variação não exclusiva da limpeza).\n"
             "Arquivos revisados: Parcial — Arquivos removidos: 53 • Tamanho lógico: 361.00 MiB.\n"
             "Lixeira de todas as unidades: Executado — Redução estimada da Lixeira: 97.28 MiB · 42 item(ns).")
    det="Ignorados por alteração, indisponibilidade ou uso: 3."
    saldo,etapas=resumo_limpeza_visual(exemplo,det)
    assert saldo==("C:","+458.39 MiB")
    assert etapas[0]==("Arquivos removidos","Parcial","53","Tamanho lógico: 361.00 MiB · Ignorados: 3")
    assert etapas[1]==("Lixeira","Executado","97.28 MiB","42 item(ns) · redução estimada")
    dlg=montar_resultado(w,"Limpeza completa","Parcial",exemplo,det)
    captura(dlg,out/f"resultado-limpeza-{tema}.png");dlg.close();dlg.deleteLater()
    imagens.append(ico.pixmap().toImage())
    assert lista.visualItemRect(lista.item(0)).y()==lista.visualItemRect(lista.item(1)).y(),(tema,lista.viewport().size(),lista.gridSize(),lista.visualItemRect(lista.item(0)),lista.visualItemRect(lista.item(1)))
    assert check.isChecked() and mixed.checkState()==Qt.PartiallyChecked
    assert progress.value()==64 and (wait.minimum(),wait.maximum())==(0,0)
    assert not desativado.isEnabled()
    assert cor_estado("Concluído")==p["sucesso"] and cor_estado("Falha")==p["erro"]
    falhas=[]
    def rejeitar():
        # Uma falha de asserção no callback não pode prender o CI num diálogo.
        dlg=app.activeModalWidget()
        try:
            assert dlg is not None
            botoes=dlg.findChild(QDialogButtonBox)
            cancel=next(b for b in botoes.buttons() if botoes.buttonRole(b)==QDialogButtonBox.RejectRole)
            assert cancel.isDefault()
            captura(dlg,out/f"confirmacao-{tema}.png")
            cancel.click()
        except Exception as exc:
            falhas.append(exc)
            if dlg is not None: dlg.reject()
            else: app.closeAllWindows()
    QTimer.singleShot(0,rejeitar)
    assert not confirmar(w,"Excluir apenas a seleção revisada?","Excluir")
    assert not falhas, falhas
# Reproduz a largura lógica de um painel em Windows com escala ampliada.
estreita=QListWidget();configurar_grade(estreita)
estreita.addItems(["Aplicativo A","Aplicativo B","Aplicativo C"])
estreita.resize(420,180);estreita.show();app.processEvents()
assert estreita.visualItemRect(estreita.item(0)).y()==estreita.visualItemRect(estreita.item(1)).y()
estreita.resize(300,180);app.processEvents()
assert estreita.visualItemRect(estreita.item(0)).y()!=estreita.visualItemRect(estreita.item(1)).y()
estreita.close()
assert imagens[0]!=imagens[1], "O ícone deve acompanhar o tema."
acao.click();desativado.click();assert clicados==[True]
w.close()
print("Fundação visual: temas, contraste, ícones, seleção, progresso e confirmação validados.")
