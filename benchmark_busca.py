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

if __name__=="__main__":main()
