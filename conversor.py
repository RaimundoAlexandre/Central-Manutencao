"""Conversão local de arquivos, sem sobrescrever originais nem resultados existentes."""
from pathlib import Path
import os
import json
import queue
import subprocess
import tempfile
import threading
import warnings
from PIL import Image, ImageOps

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
    """Preserva dimensões, corrige orientação EXIF e adapta transparência/ICO."""
    with warnings.catch_warnings():
        warnings.simplefilter("error",Image.DecompressionBombWarning)
        with Image.open(origem,formats=["JPEG","PNG","WEBP","BMP","ICO"]) as im:
            if getattr(im,"n_frames",1)>1:raise ValueError("Imagem animada não suportada; original preservado.")
            im=ImageOps.exif_transpose(im)
            if formato in ("JPG","BMP"):
                rgba=im.convert("RGBA")
                fundo=Image.new("RGB",rgba.size,"white")
                fundo.paste(rgba,mask=rgba.getchannel("A"));im=fundo
            elif formato=="ICO":
                im=im.convert("RGBA");im.thumbnail((256,256),Image.Resampling.LANCZOS)
                canvas=Image.new("RGBA",(256,256));canvas.paste(im,((256-im.width)//2,(256-im.height)//2));im=canvas
            else:
                im=im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
            opts={"quality":(95,82,60)[qualidade]} if formato in ("JPG","WEBP") else {}
            if formato=="PNG":opts["compress_level"]=(3,6,9)[qualidade]
            if formato=="WEBP" and qualidade==0:opts["lossless"]=True
            im.save(temp,format="JPEG" if formato=="JPG" else formato,**opts)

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
        if formato not in ("WAV","FLAC"):args+=["-b:a",bitrate]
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
        r=subprocess.run([str(probe),"-v","error","-protocol_whitelist","file,pipe","-f",DEMUX[extensao(origem)],
            "-show_entries","format=duration","-of","json",str(origem)],cwd=str(probe.parent),
            capture_output=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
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
        with subprocess.Popen([str(ff),*args],cwd=str(ff.parent),stdout=subprocess.PIPE,stderr=erros,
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
