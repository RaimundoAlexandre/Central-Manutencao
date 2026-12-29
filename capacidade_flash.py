"""Integração restrita com FlashTester 0.4.1. Nunca chama comandos raw."""
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
from threading import Thread
from mapa_flash import vivo,final
from capacidade_disco import BARRAMENTOS, confirmar_montagem, revalidar, volume_guid, conferir_pasta_vazia

ENGINE = "FlashTester 0.4.1"
EXIT = {"ok":0,"info":0,"fake":1,"defective":1,"read-only":1,"unreliable":1,"refused":2,"error":3,"cancelled":130}
def politica(alvo, rapido=False):
    if alvo.get("BusType") not in BARRAMENTOS or alvo.get("VhdTeste") or not volume_guid(alvo.get("VolumePath")):
        raise ValueError("Motor FlashTester restrito a volume físico USB/SD/MMC.")
    if alvo.get("DriveLetter") not in tuple("DEFGHIJKLMNOPQRSTUVWXYZ"):
        raise ValueError("Letra protegida ou desconhecida.")
    if any(alvo.get(k) is not False for k in ("IsBoot","IsSystem","IsOffline","DiskIsBoot","DiskIsSystem","DiskIsOffline","DiskIsReadOnly","DiskIsClustered","DiskBootFromDisk")):
        raise ValueError("Estado de segurança desconhecido ou protegido.")
    if any(alvo.get(k) is not False and alvo.get(k) is not None for k in ("IsReadOnly","IsHidden")) or alvo.get("VolumeReadOnly") is True:
        raise ValueError("Partição protegida.")
    if (alvo.get("IsReadOnly") is None or alvo.get("IsHidden") is None) and not (alvo.get("DiskPartitionStyle")=="MBR" and alvo.get("VolumeReadOnly") is False and alvo.get("OperationalStatus")=="Online" and alvo.get("MbrType") in (7,11,12)):
        raise ValueError("Proteção da partição não confirmada.")
    for k in ("DiskNumber","Offset","Size","DiskSize"):
        if type(alvo.get(k)) is not int or not 0<alvo[k]<2**63:raise ValueError("Geometria desconhecida.")
    if alvo["Offset"]+alvo["Size"]>alvo["DiskSize"]:raise ValueError("Geometria incompatível.")
    if rapido and str(alvo.get("FileSystem")).upper() not in ("NTFS","EXFAT"):
        raise ValueError("Modo rápido requer NTFS/exFAT; use o completo para FAT32.")
def residuo_flash(entrada,alvo):
    """Reconhece apenas a estrutura de dados criada pelo FlashTester; nenhuma escrita."""
    if entrada.name!="FlashTester":return False
    def normal(e,diretorio=False):
        st=e.stat(follow_symlinks=False)
        return (e.is_dir(follow_symlinks=False) if diretorio else e.is_file(follow_symlinks=False)) and not getattr(st,"st_file_attributes",0)&0x400
    if not normal(entrada,True):return False
    manifesto=None;dados=False
    with os.scandir(entrada.path) as itens:
        for e in itens:
            if e.name=="manifest.json" and normal(e):
                if e.stat(follow_symlinks=False).st_size>65536:return False
                try:manifesto=json.loads(Path(e.path).read_text(encoding="utf-8-sig"))
                except (ValueError,OSError):return False
            elif e.name=="probe" and normal(e,True):
                with os.scandir(e.path) as arquivos:
                    if any(not normal(f) or not re.fullmatch(r"probe[0-9]{5}\.ftp",f.name) for f in arquivos):return False
            elif normal(e) and re.fullmatch(r"[0-9]{5}\.ftd",e.name):dados=True
            else:return False
    if manifesto is None:return not dados
    return (isinstance(manifesto,dict) and manifesto.get("tool")==ENGINE and manifesto.get("mode")=="file"
            and str(manifesto.get("volume_guid","")).casefold()==alvo["VolumePath"].casefold()
            and str(manifesto.get("disk_id",""))==str(alvo["DiskNumber"]))
def prevalidar_flash(alvo, rapido=False):
    politica(alvo,rapido)
    residuos=[]
    def permitir(e):
        if residuo_flash(e,alvo):
            residuos.append(e.name);return True
        return False
    raiz,livre=revalidar(alvo,politica=lambda p:politica(p,rapido),verificar_raiz=lambda r:conferir_pasta_vazia(r,permitir=permitir))
    motor()
    return raiz,livre,bool(residuos)
def motor():
    local=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent)) / "flash_engine"
    if not getattr(sys,"frozen",False):local=Path(__file__).resolve().parent / ".buildenv" / "flash_engine"
    exe=local/"winoptimus_flash.exe"; meta=local/"motor.json"
    try:
        d=json.loads(meta.read_text(encoding="utf-8-sig"))
        digest=hashlib.sha256(exe.read_bytes()).hexdigest()
        if d.get("source")!="206380abd9e96346afa4cf42c850417ebde5fa1e" or d.get("sha256")!=digest or d.get("protocol")!=2:
            raise ValueError("Motor não corresponde ao manifesto.")
    except (OSError,ValueError) as e:raise ValueError("Motor FlashTester indisponível ou inválido: "+str(e)) from e
    return exe
def argumentos(exe,alvo,rapido,limpar=False):
    politica(alvo,rapido)
    return [str(exe),("probe" if rapido else "test")+("-clean" if limpar else ""),alvo["VolumePath"],*[str(alvo[k]) for k in ("DiskNumber","Offset","Size","DiskSize")]]
def resultado(rep,rc,alvo,rapido):
    if not isinstance(rep,dict) or rep.get("tool")!=ENGINE or rep.get("command")!=("probe" if rapido else "test"):
        raise ValueError("Relatório ausente/incompatível.")
    verdict=rep.get("verdict",{});status=verdict.get("status")
    if status not in EXIT or EXIT[status]!=rc:raise ValueError("Resultado não corresponde ao código de saída.")
    if status in ("refused","error"):
        return {"status":status,"mensagem":str(verdict.get("headline",""))[:400],"estados":(),"verificados":0,"cobertura":0}
    t=rep.get("target",{});v=t.get("volume") or {};d=t.get("disk") or {}
    if t.get("mode")!="file" or str(v.get("guid","")).casefold()!=alvo["VolumePath"].casefold() or v.get("extents")!=[[str(alvo["DiskNumber"]),alvo["Offset"],alvo["Size"]]] or d.get("id")!=str(alvo["DiskNumber"]) or d.get("bus")!=alvo["BusType"] or d.get("size")!=alvo["DiskSize"] or d.get("protected") is not None:
        raise ValueError("Identidade no relatório não corresponde ao alvo.")
    if status=="cancelled":
        return {"status":status,"mensagem":str(verdict.get("headline",""))[:400],"estados":(),"mapa":final(alvo,rapido,rep),"verificados":0,"cobertura":0}
    if rapido:
        p=rep.get("probe") or {};pos=p.get("positions");chars=p.get("status");blk=p.get("block")
        if p.get("mode")!="free-space" or not isinstance(pos,list) or not isinstance(chars,str) or len(pos)!=len(chars) or not pos or type(blk) is not int or not 0<blk<=65536 or any(type(i) is not int or not 0<=i<=alvo["DiskSize"]-blk for i in pos) or any(c not in "oxase" for c in chars):
            raise ValueError("Amostragem sem cobertura confirmada.")
        count=chars.count("o")
        if status=="ok" and (count!=len(pos) or len(pos)<16 or max(pos)<alvo["DiskSize"]//10*9):
            status="info"
        return {"status":status,"mensagem":str(verdict.get("headline",""))[:400],"estados":tuple(2 if c=="o" else 3 for c in chars),"mapa":final(alvo,rapido,rep),"verificados":count*blk,"cobertura":len(pos)*blk}
    tested=rep.get("tested")
    if type(tested) is not int or not 0<=tested<=alvo["Size"]:raise ValueError("Cobertura integral inválida.")
    vs=rep.get("verify") or [];tally=(vs[-1].get("tally") or {}) if vs else {}
    ok=tally.get("ok",0)
    if type(ok) is not int or not 0<=ok*512<=tested:raise ValueError("Bytes verificados inválidos.")
    if status=="ok" and (tested==0 or ok*512!=tested or tested<alvo["SizeRemaining"]-128*2**20):
        status="info"
    return {"status":status,"mensagem":str(verdict.get("headline",""))[:400],"estados":(),"mapa":final(alvo,rapido,rep),"verificados":ok*512,"cobertura":tested}
def executar_flash(alvo,rapido,cancelar,progresso,limpar_autorizado=False):
    pre=prevalidar_flash(alvo,rapido)
    limpar=bool(len(pre)>2 and pre[2])
    if limpar and not limpar_autorizado:raise ValueError("Resíduos de teste anteriores: confirmação de limpeza necessária.")
    exe=motor(); argv=argumentos(exe,alvo,rapido,limpar)
    if cancelar.is_set():raise ValueError("Cancelado antes de iniciar.")
    confirmar_montagem(alvo["DriveLetter"],alvo["VolumePath"])
    # Sem shell, caminho do executável fixo, stdin exclusivo para cancelamento cooperativo.
    p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
        encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    q=queue.Queue()
    def ler():
        try:
            for line in p.stdout:q.put(line)
        finally:q.put(None)
    Thread(target=ler,daemon=True).start()
    report=None;erro="";enviado=False;started=False
    while True:
        if cancelar.is_set() and not enviado:
            enviado=True
            try:p.stdin.write("cancel\n");p.stdin.flush()
            except (BrokenPipeError,OSError):pass
        try:line=q.get(timeout=.2)
        except queue.Empty:continue
        if line is None:break
        try:msg=json.loads(line)
        except ValueError:
            erro=line.strip()[:400] or erro;continue
        if not isinstance(msg,dict):continue
        if msg.get("type")=="started":started=True
        elif msg.get("type")=="error":erro=str(msg.get("message",""))[:400]
        elif msg.get("type")=="result":report=msg.get("report")
        elif msg.get("type")=="progress":
            try:progresso(str(msg.get("phase","")),int(msg.get("done",0)),int(msg.get("total",0)),vivo(alvo,rapido,msg))
            except Exception:pass
    rc=p.wait()
    p.stdin.close();p.stdout.close()
    if not started or report is None:raise RuntimeError(erro or f"Motor não iniciou/concluiu (código {rc}).")
    r=resultado(report,rc,alvo,rapido)
    if enviado and r["status"]=="ok":r["status"]="info"
    if r["status"] in ("ok","cancelled","info","fake","defective","read-only","unreliable"):
        try:
            confirmar_montagem(alvo["DriveLetter"],alvo["VolumePath"])
            conferir_pasta_vazia(alvo["VolumePath"])
        except (ValueError,OSError) as e:
            r["status"]="error";r["mensagem"]+=" · Limpeza não confirmada: "+str(e)[:150]
    return r
