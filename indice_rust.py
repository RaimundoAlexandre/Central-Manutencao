"""Ponte nativa. Apenas a enumeração e metadados são executados em Rust."""
from pathlib import Path
import ntfs_indice as ntfs


class MotorNativoIndisponivel(RuntimeError):
    """Falha da extensão ou contrato: permite reiniciar a indexação pelo Python."""


def carregar():
    """Importação opcional; Python preserva a busca se o binário estiver indisponível."""
    try:
        import winoptimus_index as native
        if native.API_VERSION != 1:
            raise ValueError("API nativa incompatível.")
        return native.Scanner
    except (ImportError, OSError, AttributeError, ValueError) as exc:
        raise MotorNativoIndisponivel(str(exc)) from exc


def scan(root, db, table, stop, progress, snapshot=None):
    """Grava lotes no staging existente, sem alterar esquema ou normalização."""
    if table not in ("entries", "incoming"):
        raise ValueError("Tabela de indexação inválida.")
    if stop.is_set():
        return None
    try:
        scanner = carregar()(str(Path(root)))
    except (OSError, RuntimeError, ValueError) as exc:
        raise MotorNativoIndisponivel(str(exc)) from exc
    return gravar(scanner, db, table, stop, progress, snapshot)


def gravar(scanner, db, table, stop, progress, snapshot=None):
    """Ponte de lotes comum aos motores nativos; staging e Unicode idênticos."""
    if table not in ("entries", "incoming"):
        raise ValueError("Tabela de indexação inválida.")
    insert = f"INSERT INTO {table}(name,path,folded,ext,size,modified) VALUES(?,?,?,?,?,?)"
    batch = []
    count = skipped = 0
    index_cache = ntfs.cache_directory()
    while not stop.is_set():
        try:
            rows, dirs, misses, done = scanner.next_batch(4096)
            scanner.approve_dirs([not ntfs.excluded_directory(path,index_cache)
                                  for _, path in dirs])
        except (OSError, RuntimeError, ValueError, UnicodeError) as exc:
            raise MotorNativoIndisponivel(str(exc)) from exc
        if stop.is_set():
            return None
        skipped += misses
        batch.extend((name, path, name.casefold(), Path(name).suffix.casefold(), size, modified)
                     for name, path, size, modified in rows)
        while len(batch) >= 4096:
            db.executemany(insert, batch[:4096])
            del batch[:4096]
            count += 4096
            progress(count)
            if stop.is_set():
                return None
            if snapshot and count % 16384 == 0:
                snapshot(count, skipped)
        if done:
            if batch:
                db.executemany(insert, batch)
                count += len(batch)
            return None if stop.is_set() else (count, skipped)
    return None
