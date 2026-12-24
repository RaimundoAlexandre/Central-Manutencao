"""Compara construção real do índice em diretório temporário; não toca dados pessoais."""
import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
from unittest.mock import patch

import indice_arquivos as index
import indice_rust as native
from testar_indice_rust import rows, equivalentes


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--arquivos",type=int,default=5000)
    cli.add_argument("--repeticoes",type=int,default=3)
    args=cli.parse_args()
    if not 1<=args.arquivos<=100_000 or not 1<=args.repeticoes<=10:
        cli.error("limites: 1–100.000 arquivos, 1–10 repetições")
    native.carregar()
    results={"python":[],"rust":[]}
    with TemporaryDirectory(prefix="WinOptimus-bench-rust-") as folder:
        base=Path(folder);root=base/"dados";root.mkdir()
        for i in range(args.arquivos):
            sub=root/str(i//200)
            if i%200==0:sub.mkdir()
            (sub/f"relatório-{i:06}.txt").write_bytes(b"fixture")
        referencia=None
        for run in range(args.repeticoes):
            for engine in (("python","rust") if run%2==0 else ("rust","python")):
                db=base/f"{engine}-{run}.sqlite"
                module,key=(index,"_scan") if engine=="python" else (native,"scan")
                original=getattr(module,key)
                tempos=[]
                def timed(*a,**kw):
                    start=perf_counter()
                    try:return original(*a,**kw)
                    finally:tempos.append(perf_counter()-start)
                t=perf_counter()
                with patch.object(module,key,new=timed):
                    assert index.montar(root,db,Event(),engine=engine)==(args.arquivos,0)
                total=perf_counter()-t
                dados=rows(db)
                if referencia is None:referencia=dados
                else:equivalentes(referencia,dados)
                results[engine].append({"total_s":total,"scan_insert_s":sum(tempos),
                                        "demais_etapas_s":max(0,total-sum(tempos)),"indice_bytes":db.stat().st_size})
                db.unlink()
    summary={k:{campo:round(median([r[campo] for r in rs]),6) for campo in rs[0]} for k,rs in results.items()}
    print(json.dumps({"arquivos":args.arquivos,"repeticoes":args.repeticoes,"medianas":summary,
                      "ganho_total":summary["python"]["total_s"]/max(summary["rust"]["total_s"],1e-9),
                      "amostras":results,"limite":"Árvore sintética, cache possivelmente quente; não mede disco inteiro ou USN"},
                     ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
