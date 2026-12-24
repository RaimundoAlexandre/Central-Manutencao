"""Diagnóstico local e isolado do WinOptimus 1.4.17. Não modifica o aplicativo.
Execute com Python 3.12 x64, como administrador, com o WinOptimus fechado.
Baixa somente quatro fontes do commit oficial, confere seus hashes Git e usa
a extensão do aplicativo já instalada. Não transmite dados nem nomes locais.
"""
import argparse
from collections import Counter
from contextlib import closing
import ctypes
from functools import wraps
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
import urllib.request
import winreg

COMMIT = "bcd6fa39537b12ba6ef7a32e2da1739b37e7d982"
REPO = "RaimundoAlexandre/Central-Manutencao"
SOURCES = {
    "indice_arquivos.py": "8dcc12f710cb8e579d2d711d2a39b346c3f41e1e",
    "indice_mft.py": "e9691c158a45d23b4823734eff19bf54a8c2c234",
    "indice_rust.py": "c461d992f345c7e9748199c7fa1aa9fe7e8c64f2",
    "ntfs_indice.py": "f82fba1dd995bfd9bebb2aca4d309072b05ccb0f",
}


def load_sources(folder):
    """Confere cada blob conhecido antes de importar as fontes oficiais."""
    for name, expected in SOURCES.items():
        url = f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/{name}"
        with urllib.request.urlopen(url, timeout=25) as response:
            data = response.read(500_001)
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if len(data) > 500_000 or actual != expected:
            raise RuntimeError("Fonte oficial não corresponde ao commit verificado")
        (folder / name).write_bytes(data)
    sys.path.insert(0, str(folder))


def app_path(override):
    """Procura instalação padrão e registro Inno Setup; não busca todo o disco."""
    if override:
        return Path(override)
    candidates = [Path.home() / "Documents" / "WinOptimus"]
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            value = winreg.QueryValueEx(key, "Personal")[0]
            candidates.append(Path(os.path.expandvars(value)) / "WinOptimus")
    except OSError:
        pass
    subkey = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{A58BFE8A-8BFA-43CD-BB32-6798609B7801}_is1"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for flag in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ | flag) as key:
                    candidates.insert(0, Path(winreg.QueryValueEx(key, "InstallLocation")[0]))
            except OSError:
                pass
    for path in candidates:
        if (path / "App" / "current.txt").is_file():
            return path
    raise RuntimeError("Instalação não localizada; use --app com a pasta do WinOptimus")


def load_native(root):
    """Carrega a mesma extensão .pyd distribuída na instalação ativa."""
    slot = (root / "App" / "current.txt").read_text(encoding="utf8").strip()
    if slot not in ("A", "B"):
        raise RuntimeError("Slot ativo inválido")
    internal = root / "App" / slot / "_internal"
    manifest = json.loads((root / "App" / slot / "WinOptimus-manifest.json").read_text(encoding="utf8"))
    if manifest.get("version") != "1.4.17":
        raise RuntimeError("Este diagnóstico é exclusivo da versão 1.4.17")
    pyd = list(internal.rglob("*winoptimus_index*.pyd"))
    if len(pyd) != 1:
        raise RuntimeError("Extensão Rust ausente ou ambígua")
    spec = importlib.util.spec_from_file_location("winoptimus_index", pyd[0])
    module = importlib.util.module_from_spec(spec)
    sys.modules["winoptimus_index"] = module
    spec.loader.exec_module(module)
    if module.API_VERSION != 1 or not hasattr(module, "MftScanner"):
        raise RuntimeError("API Rust incompatível")


def category(exc):
    """Classifica falhas sem incluir mensagens que possam conter caminhos pessoais."""
    if isinstance(exc, str):
        message = exc
        kind = None
        code = None
    else:
        kind = type(exc).__name__
        code = getattr(exc, "winerror", None) or getattr(exc, "errno", None)
        message = str(exc)
    known = {
        "Diário recriado": "diario_recriado_ou_truncado",
        "Muitas alterações": "limite_alteracoes_USN",
        "Muitas subárvores": "limite_subarvores",
        "Muitos caminhos": "limite_caminhos",
        "Subárvores grandes": "limite_linhas_subarvores",
        "Cobertura localizada": "cobertura_localizada",
        "Renomeação de diretório incompleta": "renomeacao_incompleta",
        "Pais de diretórios alterados": "pais_irresolvidos",
        "Links ou permissões": "links_ou_permissoes",
        "Alteração estrutural ambígua": "estrutura_ambigua",
        "Alteração de diretório não suportada": "estrutura_nao_suportada",
        "Arquivo com múltiplos nomes": "hardlinks",
        "Índice ainda não possui": "sem_checkpoint",
        "Registro de diretório inválido": "registro_nativo_invalido",
        "Caminho não representável": "unicode_nativo",
        "Diretório alterado ou inacessível": "pai_inacessivel",
        "Consulta NTFS indisponível": "consulta_NTFS_indisponivel",
        "Sistema de arquivos diferente": "nao_NTFS",
    }
    label = next((value for key, value in known.items() if key in message), "outro")
    if code is None:
        found = re.search(r"(?:WinError|os error|Errno)\s+(\d+)", message)
        code = int(found.group(1)) if found else None
    return {"categoria": label, "tipo": kind, "codigo": code}


class Metrics:
    """Métricas inclusivas: fases podem se sobrepor; não somar tempos de níveis diferentes."""
    def __init__(self):
        self.seconds = Counter()
        self.calls = Counter()
        self.failures = []
        self.notices = []
        self.journal = {}

    def time(self, key, fn, *args, **kwargs):
        start = perf_counter()
        self.calls[key] += 1
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            self.failures.append({"fase": key, **category(exc)})
            raise
        finally:
            self.seconds[key] += perf_counter() - start

    def info(self):
        return {"tempos_s": {k: round(v, 4) for k, v in self.seconds.items()},
                "chamadas": dict(self.calls), "falhas": self.failures,
                "mensagens": self.notices, "USN": self.journal}


def instrument(index, native, mft, ntfs):
    """Instrumenta as fontes em memória; não edita a instalação nem a base original."""
    current = [Metrics()]

    def wrap_module(module, name, label):
        original = getattr(module, name)
        @wraps(original)
        def wrapper(*args, **kwargs):
            return current[0].time(label, original, *args, **kwargs)
        setattr(module, name, wrapper)

    for name, label in (("_journal_refresh", "USN_total"), ("_refresh", "reconciliacao_total"),
                        ("_scan", "Python_varredura_total"), ("_checkpoint", "USN_checkpoint"),
                        ("_schema", "SQLite_schema"), ("_stage_subtrees", "USN_subarvores")):
        wrap_module(index, name, label)
    wrap_module(mft, "scan", "Rust_varredura_total")

    def sql_label(sql):
        sql = " ".join(sql.upper().split())
        if "VALUES('REBUILD')" in sql:
            return "SQLite_FTS_rebuild"
        if sql.startswith("PRAGMA WAL_CHECKPOINT"):
            return "SQLite_WAL_checkpoint"
        if sql.startswith("DELETE FROM ENTRIES") or ("INSERT INTO ENTRIES" in sql and "SELECT NAME" in sql):
            return "SQLite_reconciliacao"
        return "SQLite_outras"

    class Connection(sqlite3.Connection):
        def execute(self, sql, *args, **kw):
            return current[0].time(sql_label(sql), super().execute, sql, *args, **kw)
        def executemany(self, sql, *args, **kw):
            return current[0].time("SQLite_insercoes_lote", super().executemany, sql, *args, **kw)
        def commit(self):
            return current[0].time("SQLite_commit_explicito", super().commit)
        def executescript(self, sql):
            return current[0].time("SQLite_script", super().executescript, sql)
        def __exit__(self, *args):
            return current[0].time("SQLite_commit_contexto", super().__exit__, *args)

    def connect(path, timeout=10):
        db = sqlite3.connect(index._safe_database(path), timeout=timeout, factory=Connection)
        db.execute("PRAGMA trusted_schema=OFF")
        return db
    index._connect_write = connect

    class Scanner:
        def __init__(self, scanner):
            self.scanner = scanner
        def next_batch(self, *args):
            result = current[0].time("Rust_enumeracao", self.scanner.next_batch, *args)
            files, dirs, misses, _ = result
            current[0].calls["Rust_arquivos_retornados"] += len(files)
            current[0].calls["Rust_diretorios_oferecidos"] += len(dirs)
            current[0].calls["Rust_acessos_indisponiveis"] += misses
            return result
        def __getattr__(self, name):
            return getattr(self.scanner, name)

    original_gravar = native.gravar
    def gravar(scanner, *args, **kwargs):
        return current[0].time("Rust_ponte_e_gravacao", original_gravar, Scanner(scanner), *args, **kwargs)
    native.gravar = gravar
    mft.gravar = gravar

    original_changes = ntfs.Volume.changes
    try:
        cache_ref = index.cache().stat().st_ino
    except OSError:
        cache_ref = None
    def changes(volume, start, stop):
        end, records = current[0].time("USN_leitura", original_changes, volume, start, stop)
        current[0].journal = {
            "registros": len(records),
            "seguranca_links_reparse": sum(bool(r.reason & ntfs.UNSAFE_FILE) for r in records),
            "pastas_estruturais": sum(bool(r.attrs & ntfs.DIR and r.reason & ntfs.STRUCTURAL) for r in records),
            "candidatos_cache_proprio_por_id": sum(r.parent == cache_ref for r in records) if cache_ref else None,
        }
        return end, records
    ntfs.Volume.changes = changes
    wrap_module(ntfs, "structural_updates", "USN_planejamento")
    return current


def scan_once(index, current, root, identity, target, label):
    """Reproduz a decisão do botão Atualizar índice no banco descartável."""
    current[0] = m = Metrics()
    print(f"\n{label}...", flush=True)
    last = [0]
    def progress(n):
        if n - last[0] >= 50_000 or n < last[0]:
            print(f"  {n:,} arquivos processados", flush=True)
            last[0] = n
    def notice(msg):
        if "reiniciando com Python" in msg:
            m.notices.append({"evento": "fallback_Python", **category(msg)})
        elif msg.startswith("Reconciliação completa"):
            m.notices.append({"evento": "reconciliacao_integral", **category(msg)})
        elif msg.startswith("Diário NTFS"):
            m.notices.append({"evento": "USN_localizado"})
    start = perf_counter()
    try:
        result = index.montar(root, target, Event(), progress,
                              lambda: index.volumes().get(root) == identity,
                              auto=False, notice=notice)
        status = "concluido" if result else "sem_resultado"
    except Exception as exc:
        status = "falha"
        result = None
        m.failures.append({"fase": "total", **category(exc)})
    return {"modo": label, "status": status, "total_s": round(perf_counter()-start, 3),
            "resultado": result, **m.info()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", help="Pasta de instalação (opcional)")
    parser.add_argument("--unidade", default="C", choices=list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    args = parser.parse_args()
    if os.name != "nt" or sys.version_info[:2] != (3, 12) or sys.maxsize < 2**32:
        raise RuntimeError("É necessário Python 3.12 x64 no Windows")
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise RuntimeError("Abra o terminal como administrador, como o próprio WinOptimus")
    load_native(app_path(args.app))
    root = args.unidade + ":\\"
    with TemporaryDirectory(prefix="WinOptimusDiagnostico-") as work:
        folder = Path(work)
        load_sources(folder)
        import indice_arquivos as index
        import indice_rust as native
        import indice_mft as mft
        import ntfs_indice as ntfs
        identity = index.volumes().get(root)
        if not identity:
            raise RuntimeError("Unidade não disponível")
        cache = index.database(root, identity)
        configured = os.environ.get("WINOPTIMUS_INDEX_ENGINE", "batch-auto")
        if configured not in ("python", "rust", "auto", "batch", "batch-auto", "mft", "mft-auto"):
            configured = "invalido"
        report = {"versao": "1.4.17", "SQLite": sqlite3.sqlite_version,
                  "modo_configurado": configured,
                  "medicoes": []}
        current = instrument(index, native, mft, ntfs)
        # A base real permanece somente leitura; operação usa uma cópia descartável.
        previous = index.estado(cache)
        if previous is not None:
            target = folder / "copia.sqlite"
            with closing(sqlite3.connect(cache.as_uri()+"?mode=ro", uri=True)) as source:
                with closing(sqlite3.connect(target)) as dest:
                    source.backup(dest)
            report["indice_existente"] = {"arquivos": previous[1], "acessos_indisponiveis": previous[2]}
            first = scan_once(index, current, root, identity, target, "Atualizacao de copia")
            report["medicoes"].append(first)
            # Se já houve reconciliação/varredura completa, não repita.
            if ("reconciliacao_total" in first["chamadas"] or "Rust_varredura_total" in first["chamadas"]
                    or "Python_varredura_total" in first["chamadas"]):
                print("\nRELATORIO (nenhum caminho pessoal):\n"+json.dumps(report, ensure_ascii=False, indent=2))
                return
        report["medicoes"].append(scan_once(index, current, root, identity, folder / "nova.sqlite", "Construcao nova"))
        print("\nRELATORIO (nenhum caminho pessoal):\n"+json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Erros conhecidos do próprio diagnóstico são mensagens fixas; demais são classificados.
        if isinstance(exc, RuntimeError) and str(exc).startswith(("Fonte oficial", "Instalação", "Slot", "Este diagnóstico", "Extensão", "API", "É necessário", "Abra", "Unidade")):
            print(str(exc))
        else:
            print("Falha no diagnóstico:", json.dumps(category(exc), ensure_ascii=False))
        sys.exit(1)
