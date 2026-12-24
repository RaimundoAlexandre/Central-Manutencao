"""Avalia MFT direta em NTFS real, sem exportar nomes da unidade nem montar índice.

Os arquivos de teste são próprios e temporários. A enumeração do volume só
conserva IDs da fixture; metadados de terceiros não são retornados nem gravados.
"""
import json
import os
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

import ntfs_indice as ntfs
import winoptimus_index as native

VOLUME_DATA = 0x00090064
EPOCH = 116444736000000000
N = 5000


def measure(root):
    """Compara nomes, tamanho lógico e mtime da MFT com scandir e stat."""
    for i in range(N):
        folder = root / str(i // 200)
        folder.mkdir(exist_ok=True)
        (folder / f"relatório-{i}.txt").write_bytes(b"x" * (31 if i % 2 else 8192))
    os.link(root / "0" / "relatório-0.txt", root / "1" / "alias.txt")
    expected = {}
    listed = []
    t = perf_counter()
    for folder in root.iterdir():
        with os.scandir(folder) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                listed.append((Path(entry.path), info.st_size, info.st_mtime_ns))
    baseline = perf_counter() - t
    # DirEntry.stat devolve st_ino=0 no Windows; os.stat é necessário
    # para a referência de teste, não para a medição do scandir.
    parents = {}
    for path, size, mtime in listed:
        if path.parent not in parents:
            parents[path.parent] = path.parent.stat().st_ino
        parent = parents[path.parent]
        ref = path.stat().st_ino
        if ref >> 64 or not ref >> 48 or not parent >> 48:
            raise RuntimeError("Identidade NTFS não representada em os.stat")
        old_size, old_mtime, names = expected.setdefault(ref, (size, mtime, set()))
        if (size, mtime) != (old_size, old_mtime):
            raise RuntimeError("Metadados de hardlink divergentes na referência")
        names.add((parent, path.name))
    stop = Event()
    with ntfs.volume(root.anchor) as volume:
        data = volume.control(VOLUME_DATA)
        if len(data) < 96:
            raise RuntimeError("Geometria MFT incompleta")
        record_size = struct.unpack_from("<I", data, 48)[0]
        valid_length = struct.unpack_from("<q", data, 56)[0]
        if len(data) >= 104:
            major, minor = struct.unpack_from("<HH", data, 100)
            if (major, minor) not in ((3, 0), (3, 1)):
                raise RuntimeError("Versão NTFS não suportada")
        start = volume.checkpoint()
        found = set()
        count = 0
        t = perf_counter()
        for rec in volume.enumerate(stop):
            count += 1
            if rec.ref in expected:
                found.add(rec.ref)
            if count >= ntfs.MAX_PREVIEW_RECORDS:
                raise RuntimeError("Limite de enumeração atingido")
        enum_s = perf_counter() - t
        # Somente IDs de arquivos criados por este teste são consultados.
        ids = sorted(expected)
        result = {}
        t = perf_counter()
        for i in range(0, len(ids), 4096):
            result.update(native.mft_read_batch(volume.handle, record_size, ids[i:i+4096]))
        record_s = perf_counter() - t
        # Candidato direto: visita registros em uso sem depender do catálogo USN.
        if valid_length <= 0 or valid_length % record_size:
            raise RuntimeError("Geometria MFT inválida")
        cursor = valid_length // record_size - 1
        direct = {}
        walked = parsed = 0
        t = perf_counter()
        while cursor is not None:
            cursor, n, m, batch = native.mft_walk_batch(volume.handle, record_size, cursor, 8192, ids)
            walked += n
            parsed += m
            direct.update(batch)
            if walked > ntfs.MAX_PREVIEW_RECORDS:
                raise RuntimeError("Limite da leitura direta atingido")
        direct_s = perf_counter() - t
        end = volume.checkpoint()
        if start.journal != end.journal or max(end.first, end.lowest) > start.next:
            raise RuntimeError("Diário mudou durante o teste")
    rejected = mismatch = 0
    direct_mismatch = sum(direct.get(ref) != result.get(ref) or ref not in direct for ref in ids)
    for ref, (size, mtime, names) in expected.items():
        meta = result.get(ref)
        if meta is None:
            rejected += 1
            continue
        got_size, ticks, got_names = meta
        if got_size != size or abs((ticks-EPOCH)*100-mtime) > 1000 or not names.issubset(set(map(tuple,got_names))):
            mismatch += 1
    return {
        "arquivos": N+1, "ids_distintos": len(ids), "registros_no_volume": count,
        "mft_bytes": valid_length, "registro_bytes": record_size,
        "ids_encontrados_no_catalogo": len(found),
        "metadados_rejeitados": rejected, "divergencias": mismatch,
        "scandir_fixture_s": baseline, "enumeracao_volume_s": enum_s,
        "consultas_mft_fixture_s": record_s,
        "leitura_direta_volume_s": direct_s, "registros_diretos": walked,
        "arquivos_parseados_diretos": parsed, "divergencias_diretas_fixture": direct_mismatch,
        "equivalencia_fixture": rejected == mismatch == direct_mismatch == 0 and len(found) == len(ids),
        "limite": "Escopos distintos: enumeração do volume, metadados da fixture; não mede índice SQLite completo."
    }


def test_location():
    """Seleciona NTFS com diário existente, sem ativá-lo ou criar VHD."""
    candidates = [Path.cwd(), Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Temp"]
    for folder in candidates:
        if not folder.is_dir():
            continue
        try:
            with ntfs.volume(folder.anchor) as v:
                v.checkpoint()
            return folder
        except (OSError, ntfs.Unsupported):
            continue
    raise RuntimeError("Nenhum volume NTFS de teste possui diário acessível")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="WinOptimus-MFT-", dir=test_location()) as directory:
        report = measure(Path(directory))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["divergencias"] or report["metadados_rejeitados"] or not report["equivalencia_fixture"]:
        raise SystemExit("Candidato não demonstrou equivalência; manter motor existente.")
