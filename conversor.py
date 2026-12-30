"""Conversão local de arquivos, sem sobrescrever originais nem resultados existentes."""
from pathlib import Path
import os
import json
import queue
import subprocess
from processo_restrito import comando as comando_restrito
import tempfile
import threading
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QImageReader, QImageWriter, QPainter

FORMATOS = {"Imagens": ("JPG","PNG","WEBP","BMP","ICO"),
            "Áudio": ("MP3","WAV","FLAC","OGG","AAC"),
            "Vídeo": ("MP4","AVI","MKV","WEBM","MOV")}
DEMUX = {"mp3":"mp3","wav":"wav","flac":"flac","ogg":"ogg","aac":"aac",
         "mp4":"mov","mov":"mov","avi":"avi","mkv":"matroska","webm":"matroska"}

def extensao(p):
    """Normaliza JPEG, que pode aparecer como .jpeg ou .jpg."""
    x=Path(p).suffix.lower().lstrip(".")
    return "jpg" if x=="jpeg" else x

def destino_livre(origem, pasta, formato):
    """Gera um nome novo; a publicação final usa rename sem substituição no Windows."""
    base=origem.stem
    p=pasta / (base+"."+formato.lower())
    n=1
    while p.exists() or p.is_symlink() or p==origem:
        p=pasta / f"{base}_convertido{'' if n==1 else '_'+str(n)}.{formato.lower()}"
        n+=1
    return p

def imagem(origem, temp, formato, qualidade):
    """Usa os codecs Qt já distribuídos, com limite de alocação e orientação EXIF."""
    ext=extensao(origem)
    tipo=b"jpeg" if ext=="jpg" else ext.encode("ascii")
    reader=QImageReader(str(origem),tipo);reader.setAutoTransform(True)
    if not reader.canRead():raise ValueError(reader.errorString())
    count=reader.imageCount()
    if count>1 and ext!="ico":raise ValueError("Imagem animada não suportada; original preservado.")
    # APNG nem sempre é exposto como animação pelo plugin PNG; acTL precede IDAT.
    if ext=="png":
        with origem.open("rb") as f:
            f.read(8)
            while True:
                cab=f.read(8)
                if len(cab)!=8 or cab[4:] in (b"IDAT",b"IEND"):break
                if cab[4:]==b"acTL":raise ValueError("Imagem PNG animada não suportada.")
                f.seek(int.from_bytes(cab[:4],"big")+4,1)
    if ext=="ico" and count>1:
        maior=0;escolhido=0
        for i in range(min(count,64)):
            if not reader.jumpToImage(i):break
            size=reader.size();area=size.width()*size.height()
            if area>maior:maior=area;escolhido=i
        reader.jumpToImage(escolhido)
    size=reader.size()
    if not size.isValid() or size.width()*size.height()>48_000_000:raise ValueError("Imagem excede o limite de tamanho.")
    im=reader.read()
    if im.isNull():raise ValueError(reader.errorString())
    if formato in ("JPG","BMP"):
        fundo=QImage(im.size(),QImage.Format_RGB32);fundo.fill(Qt.white)
        painter=QPainter(fundo);painter.drawImage(0,0,im);painter.end();im=fundo
    elif formato=="ICO":
        if im.width()>256 or im.height()>256:im=im.scaled(256,256,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        canvas=QImage(256,256,QImage.Format_ARGB32);canvas.fill(Qt.transparent)
        painter=QPainter(canvas);painter.drawImage((256-im.width())//2,(256-im.height())//2,im);painter.end();im=canvas
    writer=QImageWriter(str(temp),b"jpeg" if formato=="JPG" else formato.lower().encode("ascii"))
    if formato=="JPG":writer.setQuality((95,82,60)[qualidade])
    elif formato=="WEBP":writer.setQuality((95,82,60)[qualidade])
    elif formato=="PNG":writer.setQuality((100,50,0)[qualidade])
    if not writer.write(im):raise RuntimeError(writer.errorString())
    del writer
    # Confere o arquivo codificado antes de publicar, usando um novo leitor.
    verificador=QImageReader(str(temp),b"jpeg" if formato=="JPG" else formato.lower().encode("ascii"))
    try:
        resultado=verificador.read()
        if resultado.isNull() or resultado.size()!=im.size():
            raise RuntimeError(f"Saída {formato} inválida: {verificador.errorString()} ({resultado.width()}×{resultado.height()}).")
    finally:
        del verificador

def argumentos(origem,temp,formato,qualidade):
    """Codificadores explícitos, primeira faixa de áudio/vídeo; nunca carrega URLs."""
    ext=extensao(origem)
    if ext not in DEMUX:raise ValueError("Formato de origem não suportado.")
    args=["-hide_banner","-nostdin","-loglevel","error","-progress","pipe:1","-nostats",
          "-protocol_whitelist","file,pipe","-f",DEMUX[ext],"-i",str(origem)]
    bitrate=("320k","192k","128k")[qualidade]
    ac={"MP3":"libmp3lame","WAV":"pcm_s16le","FLAC":"flac","OGG":"libvorbis","AAC":"aac"}
    if formato in ac:
        args+=["-map","0:a:0","-vn","-c:a",ac[formato]]
        if formato=="OGG":args+=["-q:a",str((8,5,2)[qualidade])]
        elif formato not in ("WAV","FLAC"):args+=["-b:a",bitrate]
    else:
        args+=["-map","0:v:0","-map","0:a:0?","-sn","-dn"]
        if formato=="WEBM":
            args+=["-c:v","libvpx-vp9","-crf",str((22,32,40)[qualidade]),"-b:v","0","-c:a","libopus","-b:a",bitrate]
        elif formato=="AVI":
            args+=["-c:v","mpeg4","-q:v",str((2,5,10)[qualidade]),"-c:a","libmp3lame","-b:a",bitrate]
        else:
            args+=["-c:v","libx264","-preset","fast","-crf",str((18,23,30)[qualidade]),"-c:a","aac","-b:a",bitrate]
        args+=["-vf","pad=ceil(iw/2)*2:ceil(ih/2)*2","-pix_fmt","yuv420p"]
    return args+["-y",str(temp)]

def duracao(probe,origem):
    """Duração real via ffprobe; ausência implica progresso indeterminado."""
    try:
        r=subprocess.run(comando_restrito(probe,["-v","error","-protocol_whitelist","file,pipe","-f",DEMUX[extensao(origem)],
            "-show_entries","format=duration","-of","json",str(origem)]),cwd=str(probe.parent),
            stdin=subprocess.DEVNULL,capture_output=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        n=float(json.loads(r.stdout)["format"]["duration"])
        return n if 0<n<float("inf") else None
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):return None

def transcodificar(ff,probe,origem,temp,formato,qualidade,cancelar,progresso):
    """Isola um processo por arquivo e lê stdout sem bloquear o cancelamento."""
    total=duracao(probe,origem)
    if cancelar.is_set():raise InterruptedError("Cancelado.")
    progresso(0 if total else None)
    args=argumentos(origem,temp,formato,qualidade)
    with tempfile.TemporaryFile() as erros:
        with subprocess.Popen(comando_restrito(ff,args),cwd=str(ff.parent),stdout=subprocess.PIPE,stderr=erros,
            stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            linhas=queue.Queue(maxsize=128)
            def ler():
                for linha in proc.stdout:
                    try:linhas.put_nowait(linha)
                    except queue.Full:pass
            t=threading.Thread(target=ler,daemon=True);t.start()
            try:
                while proc.poll() is None:
                    if cancelar.is_set():
                        proc.terminate()
                        try:proc.wait(timeout=3)
                        except subprocess.TimeoutExpired:proc.kill();proc.wait()
                        raise InterruptedError("Cancelado.")
                    try:linha=linhas.get(timeout=.15)
                    except queue.Empty:continue
                    if total and linha.startswith(b"out_time_us="):
                        try:progresso(min(99,max(0,int(int(linha.split(b"=",1)[1])/1e6/total*100))))
                        except ValueError:pass
                if proc.returncode:
                    erros.seek(max(0,erros.seek(0,2)-2000));msg=erros.read().decode("utf8",errors="replace").strip()
                    raise RuntimeError(msg or "FFmpeg falhou; confira os codificadores.")
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                t.join(timeout=2)
    if cancelar.is_set():raise InterruptedError("Cancelado.")

def converter_lote(arquivos,pasta,categoria,formato,qualidade,cancelar,progresso,ff=None,probe=None):
    """Publica apenas saídas concluídas. Cada falha é identificada individualmente."""
    if formato not in FORMATOS[categoria] or qualidade not in (0,1,2):raise ValueError("Opções inválidas.")
    if categoria!="Imagens" and not (ff and probe):raise ValueError("FFmpeg e FFprobe necessários.")
    resultados=[]
    for i,arquivo in enumerate(arquivos):
        if cancelar.is_set():break
        origem=Path(arquivo);temp=None
        try:
            if not origem.is_file() or origem.is_symlink():raise ValueError("Arquivo indisponível.")
            permitidos={x.lower() for x in FORMATOS[categoria]}
            if categoria=="Áudio":permitidos.update(x.lower() for x in FORMATOS["Vídeo"])
            if extensao(origem) not in permitidos:raise ValueError("Formato de entrada não suportado.")
            alvo=Path(pasta) if pasta else origem.parent
            destino=destino_livre(origem,alvo,formato)
            fd,nome=tempfile.mkstemp(prefix=".winoptimus-",suffix="."+formato.lower(),dir=alvo);os.close(fd);temp=Path(nome)
            progresso(i,len(arquivos),origem.name,None)
            if categoria=="Imagens":imagem(origem,temp,formato,qualidade)
            else:transcodificar(ff,probe,origem,temp,formato,qualidade,cancelar,lambda pct:progresso(i,len(arquivos),origem.name,pct))
            if cancelar.is_set():raise InterruptedError("Cancelado.")
            if not temp.stat().st_size:raise RuntimeError("Saída vazia.")
            # No Windows os.rename falha se o destino já existe, inclusive se surgiu durante o trabalho.
            os.rename(temp,destino);temp=None
            resultados.append((str(origem),str(destino),None))
            progresso(i+1,len(arquivos),origem.name,100)
        except InterruptedError:break
        except Exception as e:resultados.append((str(origem),None,str(e)))
        finally:
            if temp is not None:
                try:temp.unlink(missing_ok=True)
                except OSError:pass
    return resultados
