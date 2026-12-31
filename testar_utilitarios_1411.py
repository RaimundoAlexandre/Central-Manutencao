"""Regressões das quatro ferramentas, apenas no Windows, arquivos descartáveis."""
import os
import shutil
import subprocess
from testar_revisao_segura import pasta_usuario_teste
import wave
from pathlib import Path
from threading import Event
from unittest.mock import patch
from PySide6.QtCore import Qt,QEvent,QCoreApplication
from PySide6.QtGui import QKeyEvent,QImage,QImageReader,QImageWriter,QColor
from PySide6.QtWidgets import QApplication
from central import Window
from tema import aplicar_tema
import conversor as cv
import renomear as rn
import descoberta_rede as dr
from telas_utilitarios import TelaConversor,TelaRenomear,TelaRedeLocal
from teste_perifericos import TelaPerifericos
assert os.name=="nt","Validação exclusiva no Windows."
app=QApplication([]);app.setStyle("Fusion")
assert {b"jpeg",b"png",b"webp",b"bmp",b"ico"} <= {bytes(x) for x in QImageWriter.supportedImageFormats()}

def recusa(fn):
    try:fn()
    except (ValueError,OSError,RuntimeError):return
    raise AssertionError("Operação deveria ser recusada.")

with pasta_usuario_teste() as tmp:
    p=Path(tmp);orig=p/"imagem.png";img=QImage(35,27,QImage.Format_ARGB32);img.fill(QColor(10,20,30,128));assert img.save(str(orig));original=orig.read_bytes()
    for fmt in cv.FORMATOS["Imagens"]:
        r=cv.converter_lote([orig],p,"Imagens",fmt,0,Event(),lambda *_:None)
        assert len(r)==1 and not r[0][2],r
        tipo=b"jpeg" if fmt=="JPG" else fmt.lower().encode()
        assert bytes(QImageReader.imageFormat(r[0][1]))==tipo, (fmt,r)
        img=QImage(r[0][1])
        assert not img.isNull() and (img.width(),img.height())==((256,256) if fmt=="ICO" else (35,27)),(fmt,img.size())
        print(f"Imagem {fmt}: {img.width()}x{img.height()}")
    assert orig.read_bytes()==original and not list(p.glob(".winoptimus-*"))
    c=Event();c.set();assert cv.converter_lote([orig],p,"Imagens","JPG",1,c,lambda *_:None)==[]
    a=p/"a.txt";b=p/"b.txt";a.write_text("A");b.write_text("B")
    z=rn.plano([a,b],"Prefixo","teste_");assert len(z)==2
    undo,erro=rn.aplicar(z);assert not erro and len(undo)==2 and (p/"teste_a.txt").read_text()=="A"
    _,erro=rn.aplicar(undo);assert not erro and a.read_text()=="A" and b.read_text()=="B"
    recusa(lambda:rn.plano([a],"Substituir","a","NUL"))
    recusa(lambda:rn.plano([a],"Substituir","a","b"))
    z=rn.plano([a],"Maiúsculas");undo,erro=rn.aplicar(z);assert not erro and any(x.name=="A.txt" for x in p.iterdir())
    _,erro=rn.aplicar(undo);assert not erro
    z=rn.plano([a],"Prefixo","x");a.write_text("changed")
    feitos,erro=rn.aplicar(z);assert not feitos and erro and a.read_text()=="changed"
    ff=shutil.which("ffmpeg");probe=shutil.which("ffprobe")
    if ff and probe:
        ff=Path(ff).resolve();probe=Path(probe).resolve()
        # Arquivos de teste: silêncio e imagem sintética, sem mídia de terceiros.
        wav=p/"silencio.wav"
        with wave.open(str(wav),"wb") as w:w.setparams((1,2,16000,0,"NONE","not compressed"));w.writeframes(bytes(3200))
        for fmt in cv.FORMATOS["Áudio"]:
            r=cv.converter_lote([wav],p,"Áudio",fmt,1,Event(),lambda *_:None,ff,probe)
            assert r and not r[0][2],(fmt,r)
            print(f"Áudio {fmt}: convertido")
        video=p/"teste.mp4"
        subprocess.run([str(ff),"-hide_banner","-loglevel","error","-f","lavfi","-i","color=blue:s=64x64:d=0.3","-i",str(wav),"-c:v","mpeg4","-c:a","aac",str(video)],check=True,timeout=30)
        for fmt in cv.FORMATOS["Vídeo"]:
            r=cv.converter_lote([video],p,"Vídeo",fmt,1,Event(),lambda *_:None,ff,probe)
            assert r and not r[0][2],(fmt,r)
            print(f"Vídeo {fmt}: convertido")
        print("FFmpeg real: cinco formatos de áudio e cinco de vídeo aprovados.")
    else:
        raise RuntimeError("FFmpeg/FFprobe necessários à validação real dos formatos.")
    assert "-protocol_whitelist" in cv.argumentos(p/"a.mp4",p/"b.webm","WEBM",1)
    d=dict(ip="192.168.1.7",prefixo=30,mac="00:00:00:00:00:01",gateway="192.168.1.5")
    d["ip"]="192.168.1.6"
    faixa,alvos=dr.alvos(d);assert faixa=="192.168.1.4/30" and alvos==["192.168.1.5"]
    _,rows=dr.descobrir(d,Event(),lambda *_:None,lambda *_:"AA:BB:CC:DD:EE:FF");assert len(rows)==2 and rows[0][2]=="Gateway"
    assert len(dr.alvos(dict(d,prefixo=16))[1])==253
    stop=Event();stop.set();_,rows=dr.descobrir(d,stop,lambda *_:None,lambda *_:None);assert len(rows)==1
    w=Window(False)
    converter=TelaConversor(w);converter.incluir("Imagens",[str(orig)]);assert converter.iniciar.isEnabled()
    converter.tabs.setCurrentIndex(1);assert not converter.iniciar.isEnabled()
    converter.tabs.setCurrentIndex(0)
    ren=TelaRenomear(w);ren.incluir([str(a),str(b)]);ren.a.setText("novo_");assert ren.iniciar.isEnabled() and ren.prev.rowCount()==2
    with patch.object(TelaRedeLocal,"carregar",lambda self:None):rede=TelaRedeLocal(w)
    rede.receber_interfaces([dict(d,nome="Ethernet",indice=1)]);assert rede.iniciar.isEnabled()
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
    assert perif.tabs.tabText(perif.tabs.indexOf(perif.pagina_mouse))=="Mouse"
    out=Path("capturas-utilitarios-1411");out.mkdir(exist_ok=True)
    for tema in ("escuro","claro"):
        aplicar_tema(app,tema)
        for nome,dlg in (("conversor",converter),("renomear",ren),("rede",rede),("perifericos",perif)):
            dlg.resize(960,600);dlg.show();app.processEvents()
            assert dlg.width()<=1000 and dlg.height()<=650,(nome,dlg.size())
            assert dlg.grab().save(str(out/f"{nome}-{tema}.png"));dlg.hide()
    w.close()
print("Utilitários: originais, colisões, desfazer, faixa local, widgets e capturas aprovados.")
