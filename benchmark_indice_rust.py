"""Compara criação e reconciliação de índice em diretório temporário, sem dados pessoais."""
import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import perf_counter, process_time
from unittest.mock import patch
import psutil

import indice_arquivos as index
import indice_rust as native
from testar_indice_rust import rows, equivalentes


def medir(root, db, engine, n):
    """Separa varredura+gravação, total, CPU e memória amostrada por execução."""
    module,key=(index,"_scan") if engine=="python" else (native,"scan")
    original=getattr(module,key)
    tempos=[]
    def timed(*a,**kw):
        start=perf_counter()
        try:return original(*a,**kw)
        finally:tempos.append(perf_counter()-start)
    process=psutil.Process()
    inicial=process.memory_info().rss
    peak=[inicial]
    done=Event()
    def sample():
        while not done.wait(.05):
            peak[0]=max(peak[0],process.memory_info().rss)
    monitor=Thread(target=sample,daemon=True)
    monitor.start()
    t=perf_counter();cpu=process_time()
    try:
        with patch.object(module,key,new=timed):
            assert index.montar(root,db,Event(),engine=engine)==(n,0)
        total=perf_counter()-t
        cpu=process_time()-cpu
        peak[0]=max(peak[0],process.memory_info().rss)
    finally:
        done.set();monitor.join()
    return {"total_s":total,"scan_insert_s":sum(tempos),
            "demais_etapas_s":max(0,total-sum(tempos)),"cpu_s":cpu,
            "rss_pico_mib":peak[0]/2**20,
            "rss_acima_inicial_mib":(peak[0]-inicial)/2**20,
            "indice_bytes":db.stat().st_size}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--arquivos",type=int,default=5000)
    cli.add_argument("--repeticoes",type=int,default=3)
    args=cli.parse_args()
    if not 1<=args.arquivos<=100_000 or not 1<=args.repeticoes<=10:
        cli.error("limites: 1–100.000 arquivos, 1–10 repetições")
    native.carregar()
    result={fase:{"python":[],"rust":[]} for fase in ("inicial","reconciliacao")}
    with TemporaryDirectory(prefix="WinOptimus-bench-rust-") as folder:
        base=Path(folder);root=base/"dados";root.mkdir()
        for i in range(args.arquivos):
            sub=root/str(i//200)
            if i%200==0:sub.mkdir()
            (sub/f"relatório-{i:06}.txt").write_bytes(b"fixture")
        for run in range(args.repeticoes):
            order=("python","rust") if run%2==0 else ("rust","python")
            bancos={engine:base/f"{engine}-{run}.sqlite" for engine in order}
            for engine in order:
                result["inicial"][engine].append(medir(root,bancos[engine],engine,args.arquivos))
            equivalentes(rows(bancos["python"]),rows(bancos["rust"]))
            # Alteração igual para ambos os motores: a raiz temporária não possui USN próprio.
            for i in range(0,args.arquivos,100):
                (root/str(i//200)/f"relatório-{i:06}.txt").write_bytes(b"alterado"+bytes(run+1))
            for engine in reversed(order):
                result["reconciliacao"][engine].append(medir(root,bancos[engine],engine,args.arquivos))
            equivalentes(rows(bancos["python"]),rows(bancos["rust"]))
            for db in bancos.values():
                db.unlink()
    summary={fase:{k:{campo:round(median([r[campo] for r in rs]),6)
                      for campo in rs[0]} for k,rs in engines.items()} for fase,engines in result.items()}
    speed={fase:round(m["python"]["total_s"]/max(m["rust"]["total_s"],1e-9),4) for fase,m in summary.items()}
    print(json.dumps({"arquivos":args.arquivos,"repeticoes":args.repeticoes,"medianas":summary,
                      "ganho_total":speed,"amostras":result,"limite":"Árvore sintética, cache possivelmente quente; reconciliação de pasta, não USN de volume inteiro"},
                     ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
