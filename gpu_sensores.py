"""Telemetria NVIDIA pelo NVML oficial instalado com o driver; somente leitura."""
import ctypes as C
import os
from pathlib import Path
from functools import lru_cache

class Utilizacao(C.Structure):
    _fields_=[("gpu",C.c_uint),("memory",C.c_uint)]

@lru_cache(maxsize=1)
def bibliotecas():
    """Consulta diretórios protegidos do driver uma vez por sessão."""
    from sistema import SYS
    caminhos=[SYS/"nvml.dll"]
    pf=os.getenv("ProgramW6432") or os.getenv("ProgramFiles")
    if pf:caminhos.append(Path(pf)/"NVIDIA Corporation/NVSMI/nvml.dll")
    try:caminhos.extend(sorted((SYS/"DriverStore/FileRepository").glob("nv*.inf_amd64*/nvml.dll"),key=lambda p:p.stat().st_mtime,reverse=True))
    except OSError:pass
    return tuple(caminhos)

def nvml():
    """Retorna None para amostras ausentes, nunca simula utilização zero.
    Usa caminhos absolutos de instalação do driver e não pesquisa no PATH.
    """
    if os.name!="nt":return {}
    for caminho in bibliotecas():
        if not caminho.is_file():continue
        try:
            # NVML usa a convenção C; define todos os tipos antes da chamada.
            dll=C.CDLL(str(caminho),winmode=0x00001100)
            def fn(nome,*args):
                f=getattr(dll,nome);f.argtypes=list(args);f.restype=C.c_int;return f
            if fn("nvmlInit_v2")()!=0:continue
            try:
                n=C.c_uint()
                if fn("nvmlDeviceGetCount_v2",C.POINTER(C.c_uint))(C.byref(n))!=0:return {}
                rows=[]
                for i in range(min(n.value,64)):
                    h=C.c_void_p()
                    if fn("nvmlDeviceGetHandleByIndex_v2",C.c_uint,C.POINTER(C.c_void_p))(i,C.byref(h))!=0:continue
                    u=Utilizacao();t=C.c_uint();nome=C.create_string_buffer(128)
                    ok=fn("nvmlDeviceGetUtilizationRates",C.c_void_p,C.POINTER(Utilizacao))(h,C.byref(u))==0
                    tk=fn("nvmlDeviceGetTemperature",C.c_void_p,C.c_uint,C.POINTER(C.c_uint))(h,0,C.byref(t))==0
                    nk=fn("nvmlDeviceGetName",C.c_void_p,C.c_char_p,C.c_uint)(h,nome,len(nome))==0
                    rows.append({"uso":u.gpu if ok and u.gpu<=100 else None,"temp":t.value if tk else None,
                        "nome":nome.value.decode("utf-8",errors="replace") if nk else None})
                return max(rows,key=lambda r:r["uso"] if r["uso"] is not None else -1,default={})
            finally:fn("nvmlShutdown")()
        except (OSError,AttributeError,ValueError):continue
    # Preserve nvidia-smi as alternative in installations that lack a loadable NVML.
    from hardware import nvidia
    linhas=nvidia(["name","utilization.gpu","temperature.gpu"])
    if linhas:
        nome,uso,temp=linhas[0]
        return {"nome":nome,"uso":int(uso) if uso.isdigit() and int(uso)<=100 else None,"temp":int(temp) if temp.isdigit() else None}
    return {}
