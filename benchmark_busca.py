"""Medição reproduzível, dados sintéticos, sem tocar em arquivos do usuário."""
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

import indice_arquivos as index

def main():
    with TemporaryDirectory(prefix="WinOptimus-benchmark-") as tmp:
        root=Path(tmp)/"files";root.mkdir()
        for i in range(25):
            folder=root/str(i);folder.mkdir()
            for j in range(200):
                (folder/f"relatorio-{i:02}-{j:03}.txt").write_bytes(b"teste")
        db=Path(tmp)/"index.sqlite";stop=Event()
        start=perf_counter();assert index.montar(root,db,stop)==(5000,0)
        build=perf_counter()-start
        times=[]
        for _ in range(30):
            start=perf_counter();rows=index.consultar([db],"relatorio-12")
            times.append((perf_counter()-start)*1000)
            assert len(rows[0])==200 and rows[2]==5000
        times.sort()
        print(json.dumps({"arquivos":5000,"indexacao_s":round(build,3),
              "consulta_mediana_ms":round(median(times),3),"consulta_p95_ms":round(times[28],3),
              "indice_bytes":db.stat().st_size,"observacao":"Dados sintéticos; não mede MFT/USN de uma unidade inteira."},ensure_ascii=False))

def comparar_leitores():
    """Benchmark opcional em NTFS, sem ler arquivos pessoais ou exigir novo build.

    Alterna 1/4/4/1 para reduzir viés de cache e usa muitos diretórios pequenos,
    mais próximos do gargalo observado. Não é teste de desempenho garantido.
    """
    from functools import partial
    from contextlib import closing
    import sqlite3
    from indice_mft import scan
    with TemporaryDirectory(prefix="WinOptimus-leitores-") as tmp:
        base=Path(tmp);root=base/"files";root.mkdir()
        for i in range(4000):
            folder=root/str(i);folder.mkdir()
            for j in range(8):(folder/f"arquivo-{j}.txt").touch()
        times={1:[],4:[]}
        baseline=None
        for run,n in enumerate((1,4,4,1)):
            db=base/f"index-{run}.sqlite"
            start=perf_counter()
            assert index._montar(root,db,Event(),lambda _:None,lambda:True,
                                 scan=partial(scan,batch_only=True,threads=n))==(32000,0)
            times[n].append(perf_counter()-start)
            with closing(sqlite3.connect(db)) as conn:
                rows=conn.execute("SELECT name,path,folded,ext,size,modified FROM entries ORDER BY path").fetchall()
            if baseline is None:baseline=rows
            else:assert rows==baseline, "Metadados diferentes entre leitores"
        print(json.dumps({"diretorios":4000,"arquivos":32000,"leitor_1_s":times[1],
                          "leitores_4_s":times[4],"mediana_1_s":median(times[1]),
                          "mediana_4_s":median(times[4]),
                          "observacao":"Fixture NTFS sintética; não representa o disco inteiro."},ensure_ascii=False))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparar-leitores",action="store_true")
    args=parser.parse_args()
    comparar_leitores() if args.comparar_leitores else main()
