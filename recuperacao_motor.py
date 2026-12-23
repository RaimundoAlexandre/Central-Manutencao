"""Recuperação por metadados excluídos: a origem nunca é aberta para escrita."""
from dataclasses import dataclass, replace
from collections import Counter
from pathlib import Path, PureWindowsPath
from threading import Event, Thread
import hashlib
import os
import re
import subprocess
import struct
import time
import uuid

from consultas_windows import mapa_discos
from sistema import ASSETS
from recuperacao_ntfs import ler_mft, caminho_pai, nome_valido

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
    original: str = ""
    sequencia: int = 0

    @property
    def nome(self):
        return PureWindowsPath(self.original).name if self.original else self.caminho.rsplit("/", 1)[-1]

    @property
    def local(self):
        """Exibe o caminho original da Lixeira apenas quando identificado."""
        if self.original:
            return str(PureWindowsPath(self.original).parent)
        if self.caminho.casefold().startswith("/$recycle.bin/") and self.nome.upper().startswith("$R"):
            return "Original desconhecido"
        return self.caminho.rsplit("/", 1)[0] or "/"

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
    if marca != " (deleted)" or not caminho.startswith("/") or not INODE.fullmatch(inode) or not re.match(r"^(?:r|-)\/(?:r|-)", modo):
        return None
    caminho = caminho[:-len(marca)]
    if caminho == "/$OrphanFiles/$EMPTY_VOLUME_LABEL":
        return None  # Entrada sintética exFAT, não é arquivo do usuário.
    if not all(nome_valido(p) for p in caminho[1:].split("/")):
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


def linhas(saida):
    """Ignora linhas truncadas e impede alocação de memória irrestrita."""
    while linha := saida.readline(32768):
        if not linha.endswith(b"\n"):
            while linha and not linha.endswith(b"\n"):
                linha = saida.readline(32768)
            continue
        yield linha


def caminho_relativo(caminho, letra):
    """Traduz uma pasta Windows absoluta na mesma unidade para caminho no TSK."""
    p = PureWindowsPath(caminho)
    if not p.is_absolute() or p.drive.upper() != letra.upper() + ":" or any(x in (".", "..") for x in p.parts[1:]):
        raise ValueError("Escolha uma pasta localizada em uma unidade elegível.")
    return "/" + "/".join(p.parts[1:])


def localizar_pasta(origem, escopo, cancelar):
    """Resolve a pasta por diretórios alocados, sem varrer os demais arquivos."""
    if not escopo or escopo == "/":
        return None, ""
    partes = escopo.strip("/").split("/")
    if any(not p or p in (".", "..") or any(c in p for c in "\\:|\x00") for p in partes):
        raise ValueError("Caminho de busca inválido.")
    inode, real = None, []
    for parte in partes:
        def ler(saida):
            candidatos = set()
            for linha in linhas(saida):
                campos = linha.decode("utf-8", errors="replace").rstrip("\r\n").split("|")
                if len(campos) != 11:
                    continue
                _, nome, ident, modo, *_ = campos
                if (modo.startswith("d/d") and re.fullmatch(r"[0-9]{1,20}(?:-144-[0-9]{1,10})?", ident)
                        and nome.startswith("/") and nome[1:].casefold() == parte.casefold()):
                    candidatos.add((ident.split("-")[0], nome[1:]))
            return candidatos
        args = ["-D", "-u", "-m", "/", *argumentos(origem)]
        if inode is not None:
            args.append(inode)
        candidatos = executar("fls.exe", args, cancelar, ler, timeout=60)
        if len(candidatos) != 1:
            raise FileNotFoundError("Pasta não localizada nos metadados. Use Unidade inteira para ampliar a busca.")
        inode, nome = candidatos.pop()
        real.append(nome)
    return inode, "/" + "/".join(real)


def interpretar_lixeira(dados, tamanho):
    """Decodifica os metadados $I v1/v2; não aceita tamanho ou caminho incoerente."""
    try:
        if len(dados) < 24:
            return ""
        versao, original, data = struct.unpack_from("<QQQ", dados)
        if original != tamanho or data < 116444736000000000:
            return ""
        if versao == 1 and len(dados) == 544:
            texto = dados[24:].decode("utf-16-le").split("\0", 1)[0]
        elif versao == 2 and len(dados) >= 28:
            n = struct.unpack_from("<I", dados, 24)[0]
            if not 1 <= n <= 32768 or len(dados) != 28+2*n:
                return ""
            texto = dados[28:].decode("utf-16-le").rstrip("\0")
        else:
            return ""
        p = PureWindowsPath(texto)
        if (not p.is_absolute() or not re.fullmatch("[A-Za-z]:", p.drive)
                or not p.name or any(x in (".", "..") for x in p.parts[1:])
                or any(ord(c) < 32 for c in texto)):
            return ""
        return str(p)
    except (UnicodeError, ValueError, struct.error):
        return ""


def enriquecer_lixeira(origem, registros, cancelar, lote):
    """Relaciona $I e $R do mesmo diretório; se o nome não puder ser validado, conserva-o."""
    metadados = {}
    conteudos = []
    for r in registros:
        pai, nome = r.caminho.rsplit("/", 1)
        if re.fullmatch(r"(?i)\$[IR][^/]+", nome):
            chave = (pai.casefold(), nome[2:].casefold())
            if nome[:2].upper() == "$I":
                metadados.setdefault(chave, []).append(r)
            else:
                conteudos.append((chave, r))
    saida = []
    frequencias = Counter(chave for chave, _ in conteudos)
    for chave, r in conteudos:
        if cancelar.is_set():
            raise InterruptedError("Operação cancelada.")
        candidatos = metadados.get(chave, [])
        if len(candidatos) == 1 and frequencias[chave] == 1:
            info = candidatos[0]
            if info.possivel and 24 <= info.tamanho <= 65564:
                try:
                    antes = estado(origem, info, cancelar)
                    def ler_info(saida):
                        dados = saida.read(info.tamanho + 1)
                        if len(dados) != info.tamanho:
                            raise RuntimeError("Metadados da Lixeira inconsistentes.")
                        return dados
                    dados = executar("icat.exe", ["-r", *argumentos(origem), info.inode],
                                     cancelar, ler_info, timeout=30)
                    if len(dados) == info.tamanho and estado(origem, info, cancelar) == antes:
                        original = interpretar_lixeira(dados, r.tamanho)
                        if original and PureWindowsPath(original).suffix.casefold() == r.extensao:
                            r = replace(r, original=original)
                except (OSError, RuntimeError):
                    pass  # O conteúdo ainda pode ser recuperado com o nome $R.
        saida.append(r)
        if len(saida) == 128:
            lote(saida)
            saida = []
    if cancelar.is_set():
        raise InterruptedError("Operação cancelada.")
    if saida:
        lote(saida)


def caminho_ausente(origem, caminho):
    """Verifica o caminho no GUID original; falha de acesso não prova exclusão."""
    try:
        os.lstat(origem.caminho + caminho.lstrip("/").replace("/", "\\"))
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def buscar_ntfs(origem, cancelar, lote, limite, escopo, lixeira):
    """Enumera registros livres diretamente da MFT, independente do índice de diretórios."""
    dirs, livres = executar("icat.exe", [*argumentos(origem), "0"], cancelar,
                           lambda saida: ler_mft(saida, cancelar))
    cache, registros, vistos = {}, [], set()
    total = 0
    prefixo = escopo.rstrip("/").casefold()
    completo = True
    for i, seq, nomes, dados, lista in livres:
        if cancelar.is_set():
            raise InterruptedError("Operação cancelada.")
        for pai, pseq, nome, data in nomes:
            local = caminho_pai(dirs, (pai, pseq), cache)
            if local is None:
                continue  # Caminho não validável: não atribui a pasta errada.
            caminho = local + "/" + nome
            if prefixo and not caminho.casefold().startswith(prefixo + "/"):
                continue
            if lixeira and (not re.fullmatch(r"(?i)/\$Recycle\.Bin/S-1-[0-9-]+", local)
                            or not re.fullmatch(r"(?i)\$[IR][^/]+", nome)):
                continue
            chave = (i, caminho.casefold())
            if chave in vistos or not caminho_ausente(origem, caminho):
                continue
            attr, tamanho, flags = dados[0] if len(dados) == 1 else (None, 0, 0)
            if tamanho > origem.tamanho:
                continue
            possivel = attr is not None and tamanho > 0 and not lista and not flags & 0x4000
            r = Registro(caminho, f"{i}-128-{attr}" if attr is not None else str(i),
                         tamanho, data, possivel, sequencia=seq)
            vistos.add(chave)
            registros.append(r)
            total += 1
            if not lixeira and len(registros) >= 256:
                lote(registros)
                registros = []
            if total >= limite:
                completo = False
                break
        if not completo:
            break
    if lixeira:
        enriquecer_lixeira(origem, registros, cancelar, lote)
    elif registros:
        lote(registros)
    return completo


def fat_inicio_livre(origem, r, cancelar):
    """Confirma metadados e início recuperável em FAT, sem ler conteúdo.
    
    Uma entrada antiga de renomeação pode apontar para clusters ainda alocados.
    O istat usa a análise de alocação do TSK e emite setores recuperáveis somente
    se conseguir construir a extensão. Recusa resultado ausente ou ambíguo.
    """
    confirmado = False
    def ler(saida):
        nonlocal confirmado
        livre = setores = False
        for linha in linhas(saida):
            texto = linha.strip()
            if re.fullmatch(rb"(?i)Not Allocated(?: File)?", texto):
                livre = True
            elif texto == b"Sectors:":
                setores = True
            elif setores and texto:
                confirmado = livre and bool(re.fullmatch(rb"[0-9]+(?:\s+[0-9]+)*", texto)) and int(texto.split()[0]) > 0
                return False  # Basta o primeiro setor; encerra sem ler conteúdo.
        return False
    executar("istat.exe", [*argumentos(origem), r.inode], cancelar, ler, timeout=60)
    return confirmado


def buscar(origem, cancelar, lote, virtual=False, limite=LIMITE, escopo="", lixeira=False):
    """Busca excluídos na unidade ou somente na árvore do diretório selecionado."""
    validar(origem, virtual=virtual)
    if lixeira:
        escopo = "/$Recycle.Bin"
    try:
        inode, prefixo = localizar_pasta(origem, escopo, cancelar)
    except FileNotFoundError:
        if lixeira:
            # Sem diretório reconhecível, não confunde órfãos com itens da Lixeira.
            return True
        raise
    if origem.sistema == "NTFS":
        return buscar_ntfs(origem, cancelar, lote, limite, prefixo, lixeira)
    registros_lixeira = []
    def ler(saida):
        registros, total = [], 0
        for linha in linhas(saida):
            r = interpretar(linha)
            if r is None or r.tamanho > origem.tamanho:
                continue
            if prefixo:
                r = replace(r, caminho=prefixo + r.caminho)
            if not caminho_ausente(origem, r.caminho):
                continue
            if r.tamanho > 0 and not fat_inicio_livre(origem, r, cancelar):
                continue
            if lixeira:
                pai, nome = r.caminho.rsplit("/", 1)
                # Somente conteúdo/metadados da Lixeira moderna no diretório do SID.
                if not re.fullmatch(r"(?i)/\$Recycle\.Bin/S-1-[0-9-]+", pai) or not re.fullmatch(r"(?i)\$[IR][^/]+", nome):
                    continue
            registros.append(r)
            total += 1
            if len(registros) >= 256 or total >= limite:
                (registros_lixeira.extend if lixeira else lote)(registros)
                registros = []
            if total >= limite:
                return False
        if registros:
            (registros_lixeira.extend if lixeira else lote)(registros)
        return True
    args = ["-d", "-r", "-F", "-m", "/", *argumentos(origem)]
    if inode is not None:
        args.append(inode)
    completo = executar("fls.exe", args, cancelar, ler)
    if lixeira:
        enriquecer_lixeira(origem, registros_lixeira, cancelar, lote)
    return completo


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


def recuperar_selecao(origem, destino, registros, cancelar, progresso, virtual=False, escopo="", lixeira=False):
    """Revalida seleção e extrai em pasta exclusiva; nunca sobrescreve arquivos."""
    validar(origem, destino, virtual)
    selecionados = set(r for r in registros if r.possivel)
    if not selecionados:
        raise ValueError("Nenhum arquivo recuperável selecionado.")
    confirmados = set()
    buscar(origem, cancelar, lambda lote: confirmados.update(selecionados.intersection(lote)), virtual, escopo=escopo, lixeira=lixeira)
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
