"""Validação visual focada: widgets reais, sem executar operações administrativas."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

# Offscreen preserva a resolução lógica mesmo quando o desktop do runner é menor.
os.environ["QT_QPA_PLATFORM"]="offscreen"
import idioma
idioma.IDIOMA="pt"
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase,QFont,QRawFont
from PySide6.QtTest import QTest
from central import Window
from dashboard import ATALHOS,CATEGORIAS
from tema import aplicar_tema
from painel_analise import mostrar_analise
import analise_rapida as ar
import time

app=QApplication([])
app.setStyle("Fusion")
# O runner pode não disponibilizar fontes pela sessão de serviço. Registra
# explicitamente a família já utilizada pelo produto, só no teste.
fontes=Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"
for nome in ("segoeui.ttf","segoeuib.ttf","seguisb.ttf"):
    origem=fontes/nome
    if origem.exists():QFontDatabase.addApplicationFont(str(origem))
fonte=QRawFont.fromFont(QFont("Segoe UI"))
assert fonte.isValid() and fonte.supportsCharacter(ord("A")) and fonte.supportsCharacter(ord("ç")), "Fonte do Windows indisponível para captura"
destino=Path("capturas-inicio");destino.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp,patch("dashboard.DATA",Path(tmp)):
    aplicar_tema(app,"escuro")
    w=Window(False);w.show();app.processEvents()
    assert w.stack.currentWidget().widget().property("visualInicio") is True
    assert len(w.metrics)==5 and len(w.atalhos_cards)==len(w.categorias_cards)==8
    with patch.object(w,"start") as start:
        for (chave,_),b in zip(CATEGORIAS,w.categorias_cards):
            b.click();assert w.pagina_atual==chave
            assert not w.stack.currentWidget().widget().property("visualInicio")
        start.assert_not_called()
        for (_,_,acao,pagina),b in zip(ATALHOS,w.atalhos_cards):
            b.click()
            if acao:start.assert_called_with(acao)
            else:assert w.pagina_atual==pagina
    w.go("inicio")
    w.got_hw({"Windows":"Windows 11 • dados de teste","CPU":"AMD Ryzen 5 5500"})
    # Amostras e resultados explicitamente simulados, apenas para validar a pintura.
    for (_,valor,detalhe,curva),v,d in zip(w.metrics,("12%","42%","49%","78%","↓ 0.0 Mbps"),("AMD Ryzen 5 5500","GPU de teste","7.7 / 15.9 GiB","1 un. • 104 GiB livres","↑ 0.0 Mbps")):
        valor.setText(v);detalhe.setText(d)
        for amostra in (10,22,14,41,29,35,15,32,18,50,26,33,20,46,24,52,30,35,19,21,43,26,12,22,34,27,49,35,31,55,25,32,48,22,28,35,50,41,29,45,31,32,58,34,41):curva.append(amostra)
    dados={"schema":1,"data":time.time(),"resultados":{k:["sucesso","Resultado de teste"] for k,_ in ar.ITENS}}
    dados["resultados"]["limpeza"]=["aviso","Revisão sugerida"]
    mostrar_analise(w,dados)
    for tema in ("escuro","claro"):
        aplicar_tema(app,tema);QTest.qWait(50)
        for largura,altura in ((1280,720),(1024,650),(850,600)):
            w.resize(largura,altura);app.processEvents();QTest.qWait(50)
            pagina=w.stack.currentWidget()
            assert (w.width(),w.height())==(largura,altura)
            assert pagina.horizontalScrollBar().maximum()==0,(tema,largura,pagina.horizontalScrollBar().maximum())
            if largura==1280:
                assert pagina.verticalScrollBar().maximum()==0
                assert w.grab().save(str(destino/f"inicio-{tema}.png"))
    w.close()
print("Painel inicial validado.")
