"""Catálogo WinGet sob demanda: dados leves, cache validado e paginação."""
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import unicodedata

PAGINA = 50
IDADE_CACHE = 24 * 3600
MAX_BYTES = 32 * 1024 * 1024
MAX_REGISTROS = 100_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,255}")


def normalizar(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold())
                   if not unicodedata.combining(c))


def largura(c):
    if unicodedata.combining(c):
        return 0
    return 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1


def valido(n, k, v):
    return (all(isinstance(x, str) and 0 < len(x) <= 512 for x in (n, k, v))
            and ID.fullmatch(k) and "..." not in k
            and not any(unicodedata.category(c) in ("Cc", "Cs", "Cf")
                        for x in (n, k, v) for c in x)
            and "\ufffd" not in n + k + v and not any(c in v for c in "<>"))


def interpretar(texto):
    """Aceita tabelas por posição, inclusive cabeçalhos localizados; rejeita IDs cortados."""
    if len(texto) > MAX_BYTES:
        raise ValueError("Resposta WinGet excede o limite de segurança.")
    linhas = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", texto).splitlines()
    for i, linha in enumerate(linhas):
        if i == 0 or not re.fullmatch(r"\s*-{5,}\s*", linha):
            continue
        cols = list(re.finditer(r"\S+(?: \S+)*", linhas[i-1]))
        if len(cols) not in (3, 4, 5):
            continue
        inicio = [sum(largura(c) for c in linhas[i-1][:m.start()]) for m in cols]
        dados, descartados = {}, 0
        for row in linhas[i+1:]:
            if not row.strip():
                continue
            if row.isascii():
                pos = inicio
            else:
                limites, w = {0: 0}, 0
                for j, c in enumerate(row):
                    w += largura(c)
                    limites[w] = j+1
                pos = [limites.get(x, -1) for x in inicio]
            if (any(x < 0 or x > len(row) for x in pos[:3])
                    or any(x == 0 or not row[x-1].isspace() for x in pos[1:3])):
                descartados += 1
                continue
            n, k = row[pos[0]:pos[1]].strip(), row[pos[1]:pos[2]].strip()
            v = row[pos[2]:pos[3] if len(pos) >= 4 and pos[3] >= pos[2] else None].strip()
            if len(pos) >= 4 and v:
                v = v.split()[0]
            if not valido(n, k, v):
                descartados += 1
                continue
            chave = k.casefold()
            if chave not in dados:
                dados[chave] = (n, k, v)
            if len(dados) > MAX_REGISTROS:
                raise ValueError("Catálogo excede o limite de segurança.")
        if dados:
            return tuple(dados.values()), descartados
    raise ValueError("WinGet não retornou uma tabela de pacotes válida.")


@dataclass(frozen=True)
class Consulta:
    registros: tuple
    data: float
    descartados: int = 0
    origem: str = "WinGet"
    aviso: str = ""


def ler_cache(path):
    try:
        if path.stat().st_size > MAX_BYTES:
            return None
        doc = json.loads(path.read_text(encoding="utf8"))
        if doc["schema"] != 1 or not isinstance(doc["registros"], list):
            return None
        data, rows, descartados = doc["data"], doc["registros"], doc["descartados"]
        if (not isinstance(data, (int, float)) or not math.isfinite(data)
                or not 0 < data <= time.time()+60 or not isinstance(descartados, int)
                or descartados < 0 or not 0 < len(rows) <= MAX_REGISTROS):
            return None
        if not all(isinstance(r, list) and len(r) == 3 and valido(*r) for r in rows):
            return None
        if len({r[1].casefold() for r in rows}) != len(rows):
            return None
        return Consulta(tuple(map(tuple, rows)), data, descartados, "Cache")
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def salvar_cache(path, consulta):
    data = json.dumps(dict(schema=1, data=consulta.data, registros=consulta.registros,
                           descartados=consulta.descartados), ensure_ascii=False).encode()
    if len(data) > MAX_BYTES:
        raise ValueError("Cache excede o limite.")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, nome = tempfile.mkstemp(dir=path.parent, prefix="catalogo-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fp:
            fp.write(data)
        os.replace(nome, path)
    finally:
        Path(nome).unlink(missing_ok=True)


def consultar(path, buscar, forcar=False):
    anterior = ler_cache(path)
    if anterior and not forcar and time.time()-anterior.data < IDADE_CACHE:
        return anterior
    try:
        registros, descartados = interpretar(buscar())
        if anterior and len(registros) < len(anterior.registros)*0.8:
            raise ValueError("A fonte retornou um catálogo muito menor que o anterior.")
        atual = Consulta(registros, time.time(), descartados)
    except Exception as erro:
        if anterior:
            return Consulta(anterior.registros, anterior.data, anterior.descartados,
                            "Cache", "Consulta indisponível ou parcial; cache preservado.")
        raise RuntimeError("Não foi possível consultar o catálogo WinGet.") from erro
    try:
        salvar_cache(path, atual)
    except (OSError, ValueError):
        return Consulta(atual.registros, atual.data, descartados, "WinGet",
                        "Não foi possível gravar o cache.")
    return atual


class Modelo:
    def __init__(self, curados, remotos=()):
        registros = {r[2].casefold(): r for r in curados}
        novos = []
        for n,k,v in remotos:
            if k.casefold() not in registros:
                novos.append(("Outros (WinGet)", n, k, f"{k} • {v}"))
        self.rows = tuple(registros.values()) + tuple(sorted(novos, key=lambda r: normalizar(r[1])))
        self.ids = {r[2].casefold(): r[2] for r in self.rows}
        self.indice = tuple((r, normalizar(" ".join(r))) for r in self.rows)

    def filtrar(self, texto="", grupo=None):
        termos = normalizar(texto).split()
        if not termos and grupo is None:
            return self.rows
        return tuple(r for r, busca in self.indice if (grupo is None or r[0] == grupo)
                     and all(t in busca for t in termos))

    @staticmethod
    def pagina(rows, numero):
        ultimo = max(0, (len(rows)-1)//PAGINA)
        numero = min(max(0, numero), ultimo)
        return rows[numero*PAGINA:(numero+1)*PAGINA], numero, ultimo+1
