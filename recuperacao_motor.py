"""Recuperação por metadados excluídos: a origem nunca é aberta para escrita."""
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from threading import Event, Thread
import hashlib
import os
import re
import subprocess
import time
import uuid

from consultas_windows import mapa_discos
from sistema import ASSETS

LIMITE = 250_000
FORMATOS = {"NTFS": "ntfs", "FAT32": "fat32", "EXFAT": "exfat"}
BARRAMENTOS = {"USB", "SD", "MMC", "NVMe", "SATA", "ATA", "SAS", "SCSI"}
GUID = re.compile(r"\\\\\?\\Volume\{[0-9a-fA-F-]{36}\}\\")
INODE = re.compile(r"[0-9]{1,20}(?:-128-[0-9]{1,10})?")
MARCAS = {" (deleted)": False, " (deleted-realloc)": True}


@dataclass(frozen=True)
class Volume:
    """Identidade estável para revalidação de uma unidade montada."""
    disco: int
    id_disco: str
    id_particao: str
    caminho: str
    letra: str
    sistema: str
    tamanho: int
    offset: int
    nome: str

    @property
    def dispositivo(self):
        """Abre o GUID sem a barra final, como dispositivo bruto de leitura."""
        return self.caminho.rstrip("\\")

    @property
    def titulo(self):
        return f"{self.letra}:  •  {self.nome or self.sistema}  •  Disco {self.disco}"


@dataclass(frozen=True)
class Registro:
    """Entrada excluída identificada por metadados, não por conteúdo confirmado."""
    caminho: str
    inode: str
    tamanho: int
    data: int
    possivel: bool

    @property
    def nome(self):
        return self.caminho.rsplit("/", 1)[-1]

    @property
    def extensao(self):
        return PureWindowsPath(self.nome).suffix.lower()


def volumes(dados=None, destino=False, virtual=False):
    """Recusa topologias ambíguas; VHD é permitido somente em testes isolados."""
    saida = []
    for d in mapa_discos() if dados is None else dados:
        if d.get("BusType") not in BARRAMENTOS | ({"File Backed Virtual"} if virtual else set()):
            continue
        if d.get("IsOffline") is not False or d.get("IsClustered") is not False or not d.get("UniqueId"):
            continue
        if destino and d.get("IsReadOnly") is not False:
            continue
        for p in d.get("Partitions", []):
            fs = str(p.get("FileSystem") or "").upper()
            letra, caminho = p.get("DriveLetter"), p.get("VolumePath")
            if (fs not in FORMATOS or not isinstance(letra, str) or not re.fullmatch("[A-Z]", letra)
                    or not isinstance(caminho, str) or not GUID.fullmatch(caminho)
                    or not p.get("UniqueId") or p.get("IsOffline") is not False or p.get("IsHidden") is not False
                    or type(p.get("Size")) is not int or p["Size"] <= 0
                    or type(p.get("Offset")) is not int or p["Offset"] < 0):
                continue
            if destino and (p.get("IsReadOnly") is not False or p.get("IsSystem") is not False):
                continue
            saida.append(Volume(d["Number"], str(d["UniqueId"]), str(p["UniqueId"]), caminho,
                                letra, fs, p["Size"], p["Offset"], str(p.get("FileSystemLabel") or d.get("Name") or "")))
    return saida


def listar_destinos(origem, dados=None, virtual=False):
    """Nunca oferece uma segunda partição do mesmo disco de origem."""
    return [v for v in volumes(dados, destino=True, virtual=virtual)
            if v.disco != origem.disco and v.id_disco != origem.id_disco and v.caminho.lower() != origem.caminho.lower()]


def validar(origem, destino=None, virtual=False):
    """Reconsulta identidade, geometria e permissões antes de cada fase."""
    dados = mapa_discos()
    if origem not in volumes(dados, virtual=virtual):
        raise RuntimeError("Unidade de origem mudou ou foi desconectada.")
    if destino is not None and destino not in listar_destinos(origem, dados, virtual):
        raise RuntimeError("Destino não está disponível em outro disco físico.")


def interpretar(linha):
    """Interpreta o bodyfile do fls; registros reutilizados jamais são recuperáveis."""
    campos = linha.decode("utf-8", errors="replace").rstrip("\r\n").split("|")
    if len(campos) != 11:
        return None
    _, caminho, inode, modo, _, _, tamanho, _, data, _, _ = campos
    marca = next((m for m in MARCAS if caminho.endswith(m)), None)
    if not marca or not caminho.startswith("/") or not INODE.fullmatch(inode) or not re.match(r"^(?:r|-)\/(?:r|-)", modo):
        return None
    caminho = caminho[:-len(marca)]
    if caminho == "/$OrphanFiles/$EMPTY_VOLUME_LABEL":
        return None  # Entrada sintética exFAT, não é arquivo do usuário.
    if not caminho.rsplit("/", 1)[-1] or ":" in caminho or any(ord(c) < 32 for c in caminho):
        return None
    try:
        tamanho, data = int(tamanho), int(data)
    except ValueError:
        return None
    if not 0 <= tamanho <= 2**63-1:
        return None
    return Registro(caminho, inode, tamanho, data, not MARCAS[marca] and modo[2:3] == "r" and tamanho > 0)


def binarios():
    """Usa somente binários empacotados, nunca executáveis encontrados no PATH."""
    pasta = ASSETS / "tsk" / "bin"
    if not pasta.is_dir() and not getattr(__import__("sys"), "frozen", False):
        pasta = ASSETS / ".buildenv" / "tsk" / "bin"
    if not all((pasta / x).is_file() for x in ("fls.exe", "icat.exe", "istat.exe")):
        raise RuntimeError("Motor de recuperação ausente. Repare a instalação oficial.")
    return pasta.resolve()


def executar(nome, args, cancelar, consumir, timeout=3600):
    """Processo silencioso com cancelamento mesmo quando o dispositivo não responde."""
    pasta = binarios()
    inicio = time.monotonic()
    with subprocess.Popen([str(pasta / nome), *args], cwd=pasta, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as p:
        fim = Event()
        def vigiar():
            """Interrompe I/O bloqueada ao cancelar ou atingir o limite de tempo."""
            while not fim.wait(.15):
                if cancelar.is_set() or time.monotonic() - inicio > timeout:
                    try:
                        p.kill()
                    except OSError:
                        pass
                    return
        erros = bytearray()
        def drenar():
            """Drena stderr sem alocar memória proporcional à saída do processo."""
            while bloco := p.stderr.read(4096):
                if len(erros) < 4096:
                    erros.extend(bloco[:4096-len(erros)])
        t = Thread(target=vigiar, daemon=True)
        err = Thread(target=drenar, daemon=True)
        t.start()
        err.start()
        try:
            resultado = consumir(p.stdout)
            if p.poll() is None and resultado is False:
                p.kill()
            codigo = p.wait()
            err.join()
            if cancelar.is_set():
                raise InterruptedError("Operação cancelada.")
            if codigo and resultado is not False:
                raise RuntimeError(f"Não foi possível ler a unidade ({nome}, código {codigo}). {erros.decode('utf-8', errors='replace')[:250]}")
            return resultado
        finally:
            if p.poll() is None:
                p.kill()
            fim.set()
            t.join()
            err.join()


def argumentos(origem):
    """Seleciona o tipo conhecido; não interpreta imagens ou formatos arbitrários."""
    return ["-i", "raw", "-f", FORMATOS[origem.sistema], origem.dispositivo]


def buscar(origem, cancelar, lote, virtual=False, limite=LIMITE):
    """Busca somente entradas excluídas, com memória limitada e lotes para a UI."""
    validar(origem, virtual=virtual)
    def ler(saida):
        registros, total = [], 0
        while linha := saida.readline(32768):
            if not linha.endswith(b"\n"):
                while linha and not linha.endswith(b"\n"):
                    linha = saida.readline(32768)
                continue
            r = interpretar(linha)
            if r is None or r.tamanho > origem.tamanho:
                continue
            registros.append(r)
            total += 1
            if len(registros) >= 256 or total >= limite:
                lote(registros)
                registros = []
            if total >= limite:
                return False
        if registros:
            lote(registros)
        return True
    return executar("fls.exe", ["-d", "-r", "-F", "-m", "/", *argumentos(origem)], cancelar, ler)


def estado(origem, r, cancelar):
    """Confirma inode não alocado imediatamente antes e depois da extração."""
    def ler(saida):
        # O istat atual usa -B para volumes de pools, não para limitar blocos.
        # Verifica o cabeçalho e calcula um hash incremental da saída completa.
        cabecalho = saida.read(16384)
        if not re.search(rb"(?im)^\s*Not Allocated(?: File)?\s*$", cabecalho):
            raise RuntimeError("Registro reutilizado ou estado não confirmado.")
        h = hashlib.sha256(cabecalho)
        total = len(cabecalho)
        while bloco := saida.read(65536):
            total += len(bloco)
            if total > 32 * 1024**2:
                raise RuntimeError("Metadados excessivos.")
            h.update(bloco)
        return h.digest()
    return executar("istat.exe", argumentos(origem) + [r.inode.split("-")[0]], cancelar, ler, 60)


def nome_seguro(nome):
    """Remove caminhos, caracteres reservados e nomes de dispositivos Windows."""
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nome).strip(" .")
    if not nome:
        nome = "arquivo"
    if re.match(r"(?i)^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)", nome):
        nome = "_" + nome
    return nome[:180]


def recuperar_selecao(origem, destino, registros, cancelar, progresso, virtual=False):
    """Revalida seleção e extrai em pasta exclusiva; nunca sobrescreve arquivos."""
    validar(origem, destino, virtual)
    selecionados = set(r for r in registros if r.possivel)
    if not selecionados:
        raise ValueError("Nenhum arquivo recuperável selecionado.")
    confirmados = set()
    buscar(origem, cancelar, lambda lote: confirmados.update(selecionados.intersection(lote)), virtual)
    validar(origem, destino, virtual)
    raiz = Path(destino.caminho)
    pasta = raiz / ("Recuperados-WinOptimus-" + uuid.uuid4().hex[:12])
    pasta.mkdir(exist_ok=False)
    resultados = []
    for i, r in enumerate(registros, 1):
        if cancelar.is_set():
            break
        alvo = pasta / f"{i:06d}_{nome_seguro(r.nome)}"
        parcial = alvo.with_name(alvo.name + ".parcial")
        try:
            validar(origem, destino, virtual)
            if r not in confirmados:
                raise RuntimeError("Registro não está mais disponível.")
            antes = estado(origem, r, cancelar)
            n = 0
            nao_zero = False
            with parcial.open("xb") as f:
                def gravar(saida):
                    """Limita a escrita ao tamanho originalmente registrado."""
                    nonlocal n, nao_zero
                    while bloco := saida.read(1024 * 1024):
                        if n + len(bloco) > r.tamanho:
                            raise RuntimeError("Tamanho inconsistente.")
                        f.write(bloco)
                        n += len(bloco)
                        nao_zero |= bloco.count(0) != len(bloco)
                executar("icat.exe", ["-r", *argumentos(origem), r.inode], cancelar, gravar)
            if n != r.tamanho or not nao_zero or estado(origem, r, cancelar) != antes:
                raise RuntimeError("Conteúdo incompleto, zerado ou alterado.")
            parcial.rename(alvo)
            mensagem = "Extraído · integridade não confirmada"
        except (OSError, RuntimeError, InterruptedError) as erro:
            mensagem = f"Não recuperado: {erro}"
            # Não deixa como recuperado um resultado potencialmente reutilizado.
            parcial.unlink(missing_ok=True)
        resultados.append((r, mensagem))
        progresso(i, len(registros), r, mensagem)
    return str(pasta), resultados
