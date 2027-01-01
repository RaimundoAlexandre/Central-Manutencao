"""Validação dirigida das alterações de periféricos e NDT7, sem rede nem FFmpeg."""
import os
from pathlib import Path
from PySide6.QtCore import Qt,QEvent,QCoreApplication
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication,QWidget
from tema import aplicar_tema
from teste_perifericos import TelaPerifericos,codigo_fisico
assert os.name=="nt"
app=QApplication([]);app.setStyle("Fusion")
w=QWidget()
perif=TelaPerifericos(w)
press=QKeyEvent(QEvent.KeyPress,Qt.Key_A,Qt.NoModifier,30,65,0,"a")
release=QKeyEvent(QEvent.KeyRelease,Qt.Key_A,Qt.NoModifier,30,65,0,"a")
QCoreApplication.sendEvent(perif.teclado,press);assert 30 in perif.teclado.ativas
QCoreApplication.sendEvent(perif.teclado,release);assert 30 in perif.teclado.testadas and not perif.teclado.ativas
# O teclado internacional compartilha os scan codes, mas conserva teste independente.
assert len(perif.teclado.teclas)==107 and len(perif.teclado_ansi.teclas)==104
assert not ({86,115,126} & perif.teclado_ansi.teclas.keys())
assert perif.teclado_ansi.teclas[39].text()=="; :"
perif.tabs.setCurrentWidget(perif.teclado_ansi)
QCoreApplication.sendEvent(perif.teclado_ansi,press)
QCoreApplication.sendEvent(perif.teclado_ansi,release)
assert 30 in perif.teclado_ansi.testadas and not perif.teclado_ansi.ativas
perif.teclado_ansi.limpar()
assert not perif.teclado_ansi.testadas and 30 in perif.teclado.testadas
# NDT7: fixtures locais do protocolo, sem abrir conexão nem consumir banda.
from rede_motor import medida
import json
pacote={"Origin":"server","Test":"upload","TCPInfo":{"BytesReceived":125000000,"ElapsedTime":5000000,"MinRTT":20000}}
assert medida(json.dumps(pacote),"upload")== (200.0,5000000,20.0)
assert medida(json.dumps(pacote),"download")[0] is None
pacote["AppInfo"]={"NumBytes":100000000,"ElapsedTime":5000000}
assert medida(json.dumps(pacote),"upload")[0]==160.0
pacote["Origin"]="client"
assert medida(json.dumps(pacote),"upload")[0] is None
assert perif.tabs.tabText(perif.tabs.indexOf(perif.pagina_mouse))=="Mouse"
# Pares físicos: prefixo E0 não pode ser descartado, mesmo com NumLock desligado.
for make in (0x52,0x47,0x49,0x53,0x4f,0x51,0x48,0x4b,0x50,0x4d,0x1c,0x35,0x1d,0x38):
    assert codigo_fisico(make,2,0x41)==make|0x100
    assert codigo_fisico(make,0,0x41)==make
assert codigo_fisico(0x37,2,0x2c)==0x137
assert codigo_fisico(0x45,4,0x13)==0x145
assert codigo_fisico(0x45,2,0x90)==69
assert codigo_fisico(0x2a,2,0x10) is None
for teclado in (perif.teclado,perif.teclado_ansi):
    teclado.limpar()
    for scan in (0x152,0x147,0x52,0x47,0x137,0x145):
        teclado.registrar(scan,True)
        teclado.registrar(scan,False)
    assert teclado.testadas=={0x152,0x147,0x52,0x47,0x137,0x145}
    assert not teclado.ativas
    teclado.limpar();teclado.registrar(0x137,False)
    assert teclado.testadas=={0x137} and not teclado.ativas

out=Path("capturas-perifericos");out.mkdir(exist_ok=True)
for tema in ("escuro","claro"):
    aplicar_tema(app,tema)
    perif.resize(960,600);perif.show()
    for aba,nome in ((0,"abnt2"),(1,"us"),(2,"mouse")):
        perif.tabs.setCurrentIndex(aba);app.processEvents()
        assert perif.grab().save(str(out/f"{nome}-{tema}.png"))
    perif.hide();app.processEvents()
assert not perif.teclado.raw_ativo and not perif.teclado_ansi.raw_ativo
print("Periféricos e parser NDT7: verificações dirigidas aprovadas.")
