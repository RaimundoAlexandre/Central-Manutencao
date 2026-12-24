"""Enumeração nativa em lotes e motor MFT experimental, com validação de acesso.

A MFT não é uma autorização de acesso. A enumeração nativa de cada diretório
confirma FRN, atributos, nomes e metadados; registros incertos usam dados vivos.
Nenhum dado de diretórios inacessíveis é exportado do catálogo nativo.
"""
import struct
from pathlib import Path
from time import perf_counter

import ntfs_indice as ntfs
from indice_rust import MotorNativoIndisponivel, gravar

VOLUME_DATA = 0x00090064


def scan(root, db, table, stop, progress, snapshot=None, *, batch_only=False,
         notice=lambda s: None, metrics=None, threads=4):
    """Monta catálogo em memória, valida o volume e grava no staging comum.

    batch_only usa metadados vivos em NTFS, com até quatro leitores; é o padrão. O modo MFT
    nunca ativa o diário ou usa acesso bruto a setores. Falha nativa aborta
    o staging; somente o modo automático permite reiniciar pelo Python.
    """
    if stop.is_set():
        return None
    root = Path(root)
    try:
        if batch_only:
            ntfs.require_ntfs(root.anchor)
        import winoptimus_index as native
        if native.API_VERSION != 1:
            raise ValueError("API MFT incompatível")
        scanner = (native.ParallelScanner(str(root), threads) if batch_only else
                   native.MftScanner(str(root), False))
        t = perf_counter()
        if not batch_only:
            notice("Lendo metadados da MFT (somente leitura)…")
            with ntfs.volume(root.anchor) as volume:
                start = volume.checkpoint()
                data = volume.control(VOLUME_DATA)
                if len(data) < 104 or struct.unpack_from("<HH", data, 100) not in ((3, 0), (3, 1)):
                    raise ntfs.Unsupported("Versão NTFS não reconhecida")
                size = struct.unpack_from("<I", data, 48)[0]
                length = struct.unpack_from("<q", data, 56)[0]
                if not 512 <= size <= 65536 or length <= 0 or length % size:
                    raise ntfs.Unsupported("Geometria NTFS inválida")
                cursor = length // size - 1
                count = 0
                while cursor is not None:
                    if stop.is_set():
                        return None
                    cursor, n = scanner.catalog_batch(volume.handle, size, cursor, 8192)
                    count += n
                    if count > ntfs.MAX_PREVIEW_RECORDS:
                        raise ntfs.Unsupported("Limite de registros MFT")
                end = volume.checkpoint()
                if end.journal != start.journal or max(end.first, end.lowest) > start.next:
                    raise ntfs.Unsupported("Diário NTFS alterado durante a leitura")
        elapsed = perf_counter() - t
    except (ImportError, AttributeError, OSError, RuntimeError, ValueError) as exc:
        raise MotorNativoIndisponivel(str(exc)) from exc
    notice("Validando diretórios e gravando o índice…")
    t = perf_counter()
    result = gravar(scanner, db, table, stop, progress, snapshot)
    if metrics is not None:
        names, hits, fallback = scanner.stats()
        metrics.update(catalogo_s=elapsed, validar_gravar_s=perf_counter()-t,
                       nomes_mft=names, confirmados_mft=hits, metadados_vivos=fallback)
    return result
