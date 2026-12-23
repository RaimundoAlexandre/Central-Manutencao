"""SMART em modo somente leitura, via smartctl quando disponível."""
from pathlib import Path
import json
import subprocess as sp
import os
from sistema import ROOT


def consultar(exe=None,identificar=False):
    """Consulta SMART; serial opcional é usado apenas para associação inequívoca."""
    # Só usa a ferramenta externa aprovada explicitamente nesta consulta.
    if not exe:
        return []
    def chamar(args):
        p=sp.run([str(exe),*args],cwd=str(exe.parent),capture_output=True,timeout=25,creationflags=sp.CREATE_NO_WINDOW)
        return json.loads(p.stdout.decode("utf8",errors="replace"))
    try:
        devices=chamar(["--scan-open","-j"]).get("devices",[])
    except (OSError,ValueError,sp.TimeoutExpired):
        return []
    out=[]
    for dev in devices:
        if not dev.get("name") or not dev.get("type"): continue
        try:
            d=chamar(["-a","-j","-d",dev["type"],dev["name"]])
        except (OSError,ValueError,sp.TimeoutExpired):
            continue
        status=d.get("smart_status",{}).get("passed")
        nv=d.get("nvme_smart_health_information_log",{})
        a={x.get("id"):x.get("raw",{}).get("value") for x in d.get("ata_smart_attributes",{}).get("table",[])}
        def val(x,unit=""):
            return str(x)+unit if x is not None else "Não informado"
        campos={"Saúde SMART":"Aprovado" if status is True else "ATENÇÃO — falha SMART" if status is False else "Não informado",
                "Interface":d.get("device",{}).get("protocol",dev["type"]),
                "Temperatura":val(d.get("temperature",{}).get("current",nv.get("temperature"))," °C"),
                "Horas de uso":val(d.get("power_on_time",{}).get("hours",nv.get("power_on_hours"))," h"),
                "Inicializações":val(d.get("power_cycle_count",nv.get("power_cycles"))),
                "Setores realocados (ATA)":val(a.get(5)),"Setores pendentes (ATA)":val(a.get(197)),
                "Setores incorrigíveis (ATA)":val(a.get(198)),"Desgaste NVMe":val(nv.get("percentage_used"),"%"),
                "Erros de mídia NVMe":val(nv.get("media_errors"))}
        if status is None and not a and not nv:
            campos["Observação"]="O controlador não forneceu dados SMART."
        nome=str(d.get("model_name") or d.get("model_family") or dev["name"])+" • SMART"
        out.append((nome,campos,d.get("serial_number")) if identificar else (nome,campos))
    return out

def diagnostico(exe=None):
    from sistema import dados_discos, disk_cards
    try:
        nativos=disk_cards(dados_discos())
    except Exception:
        nativos=[]
    return nativos, consultar(exe)
