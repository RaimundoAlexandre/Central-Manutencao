"""Compara índice SQLite inteiro em NTFS real, sem exportar caminhos da máquina.

O volume isolado de CI, quando disponível, contém apenas a fixture. Se não
houver VHD, o benchmark mede uma pasta de teste, mas a MFT ainda lê a unidade.
"""
import json
import csv
import shutil
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
from unittest.mock import patch

import indice_arquivos as index
import indice_mft as mft
import ntfs_indice as ntfs
from benchmark_mft import test_location
from testar_indice_rust import rows, equivalentes


def populate(root, n, outside):
    """Inclui Unicode, links, exclusões, arquivos pequenos/grandes e reparse."""
    data = root / "dados"
    data.mkdir()
    for i in range(n):
        folder = data / str(i // 200)
        if i % 200 == 0:
            folder.mkdir()
        (folder / f"relatório-{i:06}.txt").write_bytes(b"x" * (31 if i % 2 else 8192))
    os.link(data / "0" / "relatório-000000.txt", data / "0" / "alias.txt")
    for name in ("$Recycle.Bin", "System Volume Information"):
        d = data / name
        d.mkdir()
        (d / "excluido.txt").touch()
    outside.mkdir()
    (outside / "fora.txt").touch()
    junction = data / "junction"
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(outside)], capture_output=True)
    if r.returncode:
        raise RuntimeError("Não foi possível criar junction de teste")
    return data, junction


def measure(root, dest, engine, *, refresh=False):
    """Mede leitura, staging, FTS, reconciliação e tempo total."""
    metrics = {}
    original = mft.scan
    def scan(*args, **kwargs):
        return original(*args, **kwargs, metrics=metrics)
    start = perf_counter()
    with patch.object(mft, "scan", side_effect=scan):
        if refresh:
            # Replica reconciliação completa após invalidação do diário.
            with patch.object(index, "_journal_refresh", side_effect=ntfs.Unsupported("fixture")):
                result = index.montar(root, dest, Event(), engine=engine)
        else:
            result = index.montar(root, dest, Event(), engine=engine)
    if result is None:
        raise RuntimeError("Índice não concluído")
    return {"total_s": perf_counter()-start, "arquivos":result[0], "acessos_indisponiveis":result[1], **metrics}


def incremental(root, data, dest, base):
    """Mede alterações de pastas contra uma nova indexação integral no VHD."""
    (data / "2").rename(data / "renamed")
    (data / "4").rename(data / "Quatro")
    (data / "Quatro").rename(data / "QUATRO")
    shutil.rmtree(data / "3")
    fresh=data / "fresh"
    fresh.mkdir()
    for i in range(10):
        (fresh / f"novo-{i}.txt").write_bytes(b"novo")
    notices=[]
    start=perf_counter()
    with patch.object(index,"_refresh",side_effect=AssertionError("Reconciliação integral inesperada")):
        result=index.montar(root,dest,Event(),notice=notices.append)
    elapsed=perf_counter()-start
    if result is None or not any("Diário NTFS" in n for n in notices):
        raise AssertionError("Atualização localizada não ocorreu")
    fresh_db=base / "referencia-final.sqlite"
    start=perf_counter()
    baseline=index.montar(root,fresh_db,Event())
    full=perf_counter()-start
    equivalentes(rows(dest),rows(fresh_db))
    assert result==baseline
    return {"incremental_s":elapsed,"integral_s":full,"arquivos":result[0],"equivalencia":True}


def benchmark(root, base, n, isolated=False):
    data, junction = populate(root, n, base / "fora")
    engines = ("python", "mft", "batch")
    bancos = {engine: base / f"{engine}.sqlite" for engine in engines}
    report = {}
    denied=None
    sid=None
    try:
        if isolated:
            # ACL somente em pasta da fixture; restauração garantida em finally.
            out=subprocess.check_output(["whoami","/user","/fo","csv","/nh"],text=True)
            sid=next(row[1].strip() for row in csv.reader(out.splitlines()) if len(row)==2)
            denied=data / "denied"
            denied.mkdir()
            (denied / "secreto.txt").touch()
            subprocess.run(["icacls",str(denied),"/deny",f"*{sid}:(RD)"],check=True,capture_output=True)
            try:
                with os.scandir(denied) as it:
                    next(it,None)
            except PermissionError:
                pass
            else:
                raise AssertionError("ACL da fixture não bloqueou enumeração")

        for phase, order in (("inicial", engines), ("reconciliacao", tuple(reversed(engines)))):
            if phase == "reconciliacao":
                (data / "0" / "relatório-000000.txt").write_bytes(b"alterado")
                (data / "0" / "relatório-000001.txt").unlink()
                (data / "0" / "novo.txt").touch()
            report[phase] = {engine: measure(root, bancos[engine], engine, refresh=phase=="reconciliacao")
                             for engine in order}
            ref = rows(bancos["python"])
            for other in ("mft", "batch"):
                equivalentes(ref, rows(bancos[other]))
                if report[phase][other]["acessos_indisponiveis"] != report[phase]["python"]["acessos_indisponiveis"]:
                    raise AssertionError("Contagem de acessos indisponíveis divergente")
            assert len(ref) == n+1
            assert all(r[0] not in ("fora.txt", "excluido.txt", "secreto.txt") for r in ref)
            assert report[phase]["mft"]["confirmados_mft"] > n * .9
            assert report[phase]["mft"]["confirmados_mft"] + report[phase]["mft"]["metadados_vivos"] == n+1
            for query, filters in (("relatório", {"extension":".txt"}), ("alias", {}), ("", {"min_size":8192})):
                # LIMIT tem ordem não especificada; comparar contagens e resultados
                # completos apenas quando a consulta é menor que o limite.
                outputs=[index.consultar([bancos[e]],query,details=True,**filters)[:4] for e in engines]
                assert all(x[1:]==outputs[0][1:] for x in outputs)
                if not outputs[0][1]:
                    for actual in outputs[1:]:
                        equivalentes(sorted(outputs[0][0]),sorted(actual[0]))
        # Cancelamento após gravação parcial não pode promover índice.
        cancel=base/"cancel.sqlite"
        stop=Event()
        assert index.montar(root,cancel,stop,progress=lambda _:stop.set(),engine="batch") is None
        assert not cancel.exists()
        if isolated:
            report["diario_estrutural"]=incremental(root,data,bancos["python"],base)
        return report
    finally:
        if denied is not None and sid is not None:
            subprocess.run(["icacls",str(denied),"/remove:d",f"*{sid}"],check=True,capture_output=True)
        os.rmdir(junction)


if __name__ == "__main__":
    n=int(os.environ.get("ARQUIVOS","50000"))
    if not 5000<=n<=100000:
        raise ValueError("Limite da fixture: 5.000–100.000")
    isolated=os.environ.get("WINOPTIMUS_TEST_VHD")
    with TemporaryDirectory(prefix="WinOptimus-MFT-DB-") as temp:
        base=Path(temp)
        if isolated:
            root=Path(isolated)
            assert root==Path(root.anchor) and root.exists()
            report=benchmark(root,base,n,isolated=True)
        else:
            with TemporaryDirectory(prefix="WinOptimus-MFT-",dir=test_location()) as folder:
                report=benchmark(Path(folder),base,n)
    print(json.dumps({"arquivos_fixture":n+1,"volume_isolado":bool(isolated),
                      "equivalencia":True,"fases":report},ensure_ascii=False,indent=2))
