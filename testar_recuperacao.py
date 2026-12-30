"""Validação do fluxo integrado, proteção do destino e recuperação real em VHDs."""
import os
import tempfile
from pathlib import Path
from dataclasses import replace
from io import BytesIO
from recuperacao_ntfs import interpretar_mft, ler_mft, caminho_pai
from threading import Event
from unittest.mock import patch
import hashlib
import subprocess
import time
import struct

from recuperacao_motor import interpretar, nome_seguro, volumes, listar_destinos, buscar, recuperar_selecao, interpretar_lixeira, caminho_relativo
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from recuperacao import TelaRecuperacao
from tema import aplicar_tema


def registro(nome, marca=" (deleted)", inode="123-128-1"):
    """Gera uma linha representativa do formato oficial, sem acesso a disco."""
    return interpretar(f"0|/{nome}{marca}|{inode}|r/rrw-r--r--|0|0|12|0|1|0|0\n".encode())


def disco(n):
    """Volume sintético com identificadores distintos para regressões de segurança."""
    p = dict(UniqueId=f"p{n}", DriveLetter=chr(67+n), Size=2**30, Offset=2**20,
             VolumePath="\\\\?\\Volume{12345678-1234-1234-1234-123456789ab"+str(n)+"}\\",
             FileSystem="NTFS", IsHidden=False, IsOffline=False, IsReadOnly=False,
             IsBoot=n==0, IsSystem=False)
    return dict(Number=n, UniqueId=f"d{n}", BusType="NVMe", Name="Teste",
                IsOffline=False, IsReadOnly=False, IsClustered=False, Partitions=[p])


r1 = registro("foto.jpg")
assert registro("arquivo.pdf", " (deleted-realloc)") is None
r2 = replace(registro("arquivo.pdf"), possivel=False)
assert r1.possivel and not r2.possivel
assert caminho_relativo(r"C:\Users\Teste\Imagens", "C") == "/Users/Teste/Imagens"
try:
    caminho_relativo(r"D:\Imagens", "C")
except ValueError:
    pass
else:
    raise AssertionError("Pasta de outra unidade aceita")
def meta_lixeira(caminho, tamanho, versao=2):
    """Gera metadados Windows $I, somente para a mídia descartável de teste."""
    nome = (caminho + "\0").encode("utf-16-le")
    cabecalho = struct.pack("<QQQ", versao, tamanho, 134100000000000000)
    return cabecalho + (struct.pack("<I", len(nome)//2) + nome if versao == 2 else nome.ljust(520, b"\0"))
assert interpretar_lixeira(meta_lixeira(r"C:\Imagens\foto.jpg", 12), 12) == r"C:\Imagens\foto.jpg"
assert interpretar_lixeira(meta_lixeira(r"C:\Imagens\foto.jpg", 12, 1), 12) == r"C:\Imagens\foto.jpg"
assert not interpretar_lixeira(meta_lixeira(r"C:\Imagens\foto.jpg", 12), 13)

assert interpretar(b"0|/recuperar.txt (deleted)|38-128-1|-/rrwxrwxrwx|0|0|500|1|1|1|1\r\n").possivel
assert interpretar(b"0|/recuperar.txt ($FILE_NAME) (deleted)|38-48-2|-/rrwxrwxrwx|0|0|92|1|1|1|1\r\n") is None
assert listar_destinos(volumes([disco(0), disco(1)])[1], [disco(0), disco(1)]) == [volumes([disco(0), disco(1)])[0]]
assert registro("atual.txt", "") is None
assert registro("$OrphanFiles/$EMPTY_VOLUME_LABEL") is None
assert registro("a.txt:ads") is None
assert nome_seguro("CON.txt").startswith("_")
assert "/" not in nome_seguro("../teste.txt")
dados = [disco(0), disco(1)]
origem, destino = volumes(dados)
assert listar_destinos(origem, dados) == [destino]
dados[1]["UniqueId"] = dados[0]["UniqueId"]
assert not listar_destinos(origem, dados)

# Evidência observada em pendrives MBR: null não significa False.
mbr=disco(2);mbr.update(BusType="USB",PartitionStyle="MBR")
mp=mbr["Partitions"][0]
mp.update(MbrType=7,OperationalStatus="Online",IsHidden=None,IsReadOnly=None,VolumeReadOnly=False)
assert len(volumes([mbr]))==len(volumes([mbr],destino=True))==1
mp["VolumeReadOnly"]=True
assert len(volumes([mbr]))==1 and not volumes([mbr],destino=True)
mp["VolumeReadOnly"]=None
assert not volumes([mbr]) and not volumes([mbr],destino=True)
mp["VolumeReadOnly"]=False
for campo,valor in (("IsHidden",True),("IsOffline",True),("MbrType",0x27),("OperationalStatus","Offline"),("VolumePath","E:\\")):
    velho=mp[campo];mp[campo]=valor
    assert not volumes([mbr]) and not volumes([mbr],destino=True),campo
    mp[campo]=velho
mp["IsSystem"]=True
assert not volumes([mbr],destino=True)
mp["IsSystem"]=False
mbr["PartitionStyle"]="GPT"
assert not volumes([mbr]) and not volumes([mbr],destino=True)
mbr["PartitionStyle"]="MBR"
mbr["IsReadOnly"]=True
assert not volumes([mbr],destino=True)

def mft_teste(ident, flags, nome, pai=5, pseq=1, seq=1):
    """Constrói registro FILE com atributos residentes e fixups para testar o parser."""
    d = bytearray(1024)
    d[:4] = b"FILE"
    struct.pack_into("<HH", d, 4, 48, 3)
    struct.pack_into("<HHHHIIQ", d, 16, seq, 1, 56, flags, 0, 1024, 0)
    struct.pack_into("<I", d, 44, ident)
    n = nome.encode("utf-16-le")
    v = bytearray(66 + len(n))
    struct.pack_into("<Q", v, 0, pai | (pseq << 48))
    v[64:66] = bytes((len(n)//2, 1))
    v[66:] = n
    a = 56
    for tipo, conteudo, attr in ((0x30, v, 2), (0x80, b"teste", 3)):
        t = (24 + len(conteudo) + 7) & ~7
        struct.pack_into("<IIBBHHHIHH", d, a, tipo, t, 0, 0, 0, 0, attr, len(conteudo), 24, 0)
        d[a+24:a+24+len(conteudo)] = conteudo
        a += t
    struct.pack_into("<I", d, a, 0xffffffff)
    struct.pack_into("<I", d, 24, a+4)
    d[48:54] = b"US" + d[510:512] + d[1022:1024]
    d[510:512] = d[1022:1024] = b"US"
    return bytes(d)


mft = [bytes(1024)] * 30
mft[0] = mft_teste(0, 1, "$MFT")
mft[5] = mft_teste(5, 3, ".")
mft[24] = mft_teste(24, 3, "Imagens")
mft[25] = mft_teste(25, 0, "apagado.jpg", 24)
mft[26] = mft_teste(26, 1, "vivo.jpg", 24)
mft[27] = mft_teste(27, 0, "pai-reutilizado.jpg", 24, pseq=2)
mft[28] = mft_teste(28, 0, "corrompido.jpg", 24)[:-2] + b"XX"
dirs, livres = ler_mft(BytesIO(b"".join(mft)), Event())
assert [r[0] for r in livres] == [25, 27]
assert caminho_pai(dirs, (24, 1), {}) == "/Imagens"
assert caminho_pai(dirs, (24, 2), {}) is None
assert livres[0][3] == [(3, 5, 0)]
from recuperacao_motor import buscar_ntfs
resultado = []
with patch("recuperacao_motor.executar", return_value=(dirs, livres)), patch("recuperacao_motor.caminho_ausente", return_value=True):
    assert buscar_ntfs(origem, Event(), resultado.extend, 100, "/Imagens", False)
assert len(resultado) == 1 and resultado[0].caminho == "/Imagens/apagado.jpg" and resultado[0].inode == "25-128-3"
with patch("recuperacao_motor.executar", return_value=(dirs, livres)), patch("recuperacao_motor.caminho_ausente", return_value=False):
    resultado = []
    assert buscar_ntfs(origem, Event(), resultado.extend, 100, "/Imagens", False)
    assert not resultado  # Nome recriado não é exibido.

app = QApplication([])
janela = TelaRecuperacao(None, carregar=False)
janela.preencher([origem, destino])
janela.modelo.adicionar([r1, r2, registro("texto.txt", inode="124-128-1")])
assert janela.modelo.setData(janela.modelo.index(0, 0), Qt.Checked, Qt.CheckStateRole)
assert not janela.modelo.setData(janela.modelo.index(1, 0), Qt.Checked, Qt.CheckStateRole)
janela.filtro.setText(".jpg")
assert janela.proxy.rowCount() == 1 and janela.modelo.selecionados == {r1}
janela.filtro.clear()
janela.local_busca.setCurrentIndex(1)
assert not janela.buscar.isEnabled() and not janela.modelo.registros
janela.local_busca.setCurrentIndex(2)
assert janela.buscar.isEnabled() and janela.lixeira
janela.local_busca.setCurrentIndex(0)
janela.modelo.adicionar([r1, r2])
pasta = Path("capturas-recuperacao")
pasta.mkdir(exist_ok=True)
for tema in ("escuro", "claro"):
    aplicar_tema(app, tema)
    janela.resize(960, 550)
    janela.show()
    app.processEvents()
    assert janela.width() <= 960 and janela.height() <= 580
    assert janela.grab().save(str(pasta / f"{tema}.png"))
janela.close()
print("Interface, filtro, seleção, proteção do destino e parsing aprovados.")


def teste_nativo():
    """Cria e identifica dois VHDs descartáveis; nunca altera disco do host."""
    from disco_operacoes import literal
    from sistema import ps, read_json
    from consultas_windows import mapa_discos
    with tempfile.TemporaryDirectory(prefix="wo-recuperacao-") as tmp:
        anexos = []
        def criar(nome, formato, estilo="GPT"):
            vhd = Path(tmp) / (nome + ".vhd")
            script = Path(tmp) / (nome + ".txt")
            script.write_text(f'create vdisk file="{vhd}" maximum=256 type=fixed\nselect vdisk file="{vhd}"\nattach vdisk\n', encoding="ascii")
            subprocess.run(["diskpart.exe", "/s", str(script)], check=True, capture_output=True, timeout=120)
            anexos.append(vhd)
            alvo = literal(str(vhd))
            r = read_json(f"""
                $d=Get-DiskImage -ImagePath {alvo} | Get-Disk
                if(@($d).Count -ne 1 -or $d.BusType.ToString() -ne 'File Backed Virtual' -or $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or $d.PartitionStyle -ne 'RAW'){{throw 'VHD não confirmado'}}
                Initialize-Disk -InputObject $d -PartitionStyle {estilo}
                $p=New-Partition -DiskNumber $d.Number -UseMaximumSize -AssignDriveLetter
                Format-Volume -Partition $p -FileSystem {formato} -Confirm:$false -Force | Out-Null
                ConvertTo-Json -InputObject @($d.Number) -Compress
            """)
            assert len(r) == 1
            for _ in range(10):
                vs = [v for v in volumes(mapa_discos(para_recuperacao=True), virtual=True) if v.disco == r[0]]
                if len(vs) == 1:
                    return vs[0]
                time.sleep(1)
            raise AssertionError("VHD sem volume elegível.")
        try:
            destino = criar("destino", "NTFS", "MBR")
            for fs, estilo in (("NTFS","GPT"),("FAT32","MBR"),("exFAT","MBR")):
                origem = criar("origem-" + fs, fs, estilo)
                dados = b"WinOptimus recovery test " * 20
                nome = "recuperar.txt"
                raiz = Path(origem.letra + ":/")
                pasta_teste = raiz / "Imagens" / "Subpasta"
                pasta_teste.mkdir(parents=True)
                alvo = pasta_teste / nome
                fora = raiz / "fora.txt"
                fora.write_bytes(dados)
                with alvo.open("xb") as f:
                    f.write(dados)
                    f.flush()
                    os.fsync(f.fileno())
                vivo = alvo.with_name("vivo.txt")
                vivo.write_bytes(b"nao listar")
                # Arquivos ativos, renomeados e recriados não devem aparecer.
                antigo = pasta_teste / "renomeado.txt"
                antigo.write_bytes(dados)
                antigo.rename(pasta_teste / "novo.txt")
                recriado = pasta_teste / "recriado.txt"
                recriado.write_bytes(dados)
                recriado.unlink()
                recriado.write_bytes(b"arquivo atual")
                alvo.unlink()
                fora.unlink()
                encontrados = []
                buscar(origem, Event(), encontrados.extend, virtual=True, escopo="/Imagens")
                print(fs, "registros:", encontrados[:20], flush=True)
                if not encontrados:
                    from recuperacao_motor import binarios, argumentos
                    for flags in (["-d", "-r", "-F", "-m", "/"], ["-d", "-r", "-F", "-l", "-p"], ["-r", "-m", "/"]):
                        proc = subprocess.run([str(binarios()/"fls.exe"), *flags, *argumentos(origem)], capture_output=True, timeout=30)
                        print("Diagnóstico fls", flags, proc.returncode, repr(proc.stdout[:14000]), repr(proc.stderr[:3000]), flush=True)
                assert not any(r.nome == vivo.name or r.nome.lower().endswith("ora.txt") for r in encontrados)
                assert not any(r.nome.casefold() in {"renomeado.txt", "novo.txt", "recriado.txt"} for r in encontrados)
                assert any(r.caminho == "/Imagens/Subpasta/recuperar.txt" for r in encontrados)
                excluidos = [r for r in encontrados if r.nome.lower().endswith("ecuperar.txt") and r.possivel]
                assert len(excluidos) == 1, (fs, encontrados)
                pasta, resultados = recuperar_selecao(origem, destino, excluidos, Event(), lambda *a: print(a, flush=True), virtual=True, escopo="/Imagens")
                arquivos = list(Path(pasta).iterdir())
                if not arquivos:
                    from recuperacao_motor import binarios, argumentos
                    proc = subprocess.run([str(binarios()/"istat.exe"), *argumentos(origem), excluidos[0].inode.split("-")[0]], capture_output=True, timeout=30)
                    print("istat", repr(proc.stdout[:12000]), repr(proc.stderr[:2000]), flush=True)
                assert len(arquivos) == 1, resultados
                assert hashlib.sha256(arquivos[0].read_bytes()).digest() == hashlib.sha256(dados).digest()
                print(fs, "recuperação direcionada real e SHA-256 idêntico.", flush=True)
                todos = []
                buscar(origem, Event(), todos.extend, virtual=True)
                assert any(r.nome.lower().endswith("ora.txt") for r in todos), todos
                if fs == "NTFS":
                    # Par no formato real da Lixeira, criado e excluído apenas no VHD.
                    # Não chama SHEmptyRecycleBin: não toca na Lixeira do host.
                    lixeira = raiz / "$Recycle.Bin" / "S-1-5-21-100-200-300-1001"
                    lixeira.mkdir(parents=True, exist_ok=True)
                    original = origem.letra + r":\Imagens\foto.jpg"
                    i = lixeira / "$IABC123.jpg"
                    r = lixeira / "$RABC123.jpg"
                    i.write_bytes(meta_lixeira(original, len(dados)))
                    r.write_bytes(dados)
                    sem_info = lixeira / "$RDEF456.txt"
                    sem_info.write_bytes(dados)
                    i.unlink()
                    r.unlink()
                    sem_info.unlink()
                    encontrados = []
                    buscar(origem, Event(), encontrados.extend, virtual=True, lixeira=True)
                    print("Lixeira", encontrados, flush=True)
                    assert len(encontrados) == 2 and any(r.nome == "$RDEF456.txt" and not r.original for r in encontrados)
                    encontrados = [r for r in encontrados if r.original == original]
                    assert len(encontrados) == 1 and encontrados[0].nome == "foto.jpg"
                    pasta, resultados = recuperar_selecao(origem, destino, encontrados, Event(), lambda *a: print(a, flush=True), virtual=True, lixeira=True)
                    arquivos = list(Path(pasta).iterdir())
                    assert len(arquivos) == 1 and arquivos[0].name.endswith("foto.jpg") and arquivos[0].read_bytes() == dados
                    print("Lixeira: nome original e dados confirmados.", flush=True)
        finally:
            for vhd in reversed(anexos):
                ps(f"Dismount-DiskImage -ImagePath {literal(str(vhd))}", 60)


if os.name == "nt" and os.getenv("WINOPTIMUS_TEST_RECUPERACAO") == "1":
    teste_nativo()
