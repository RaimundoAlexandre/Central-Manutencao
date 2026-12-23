"""Prepara a distribuição oficial fixa do TSK para o pacote incremental."""
import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

VERSAO = "4.15.0"
BASE = f"https://github.com/sleuthkit/sleuthkit/releases/download/sleuthkit-{VERSAO}/"
ZIP = f"sleuthkit-{VERSAO}-win32.zip"
FONTE = f"sleuthkit-{VERSAO}.tar.gz"
HASHES = {
    ZIP: "c2ebab8105b893d97bd8ce35b88e01985e2a106efc97f03adf95840a631b20ce",
    FONTE: "3a8c1e7d18a9b81f3e5e8aa78313974aceaafc6e051d636bc92cd7168286eca9",
}
EXES = {"fls.exe", "icat.exe", "istat.exe"}
RAIZ = Path(__file__).resolve().parent / ".buildenv"


def obter(nome):
    """Confere o arquivo integral antes de permitir extração ou distribuição."""
    pasta = RAIZ / "tsk-download"
    pasta.mkdir(parents=True, exist_ok=True)
    alvo = pasta / nome
    if alvo.is_file() and hashlib.sha256(alvo.read_bytes()).hexdigest() == HASHES[nome]:
        return alvo
    with urllib.request.urlopen(BASE + nome, timeout=60) as resposta:
        dados = resposta.read(64 * 1024**2 + 1)
    if len(dados) > 64 * 1024**2 or hashlib.sha256(dados).hexdigest() != HASHES[nome]:
        raise RuntimeError("Distribuição TSK não corresponde ao SHA-256 oficial.")
    alvo.write_bytes(dados)
    return alvo


def preparar():
    """Inclui somente os utilitários utilizados, dependências e avisos do fornecedor."""
    arquivo, fonte = obter(ZIP), obter(FONTE)
    destino = RAIZ / "tsk"
    temporario = RAIZ / "tsk-stage"
    shutil.rmtree(temporario, ignore_errors=True)
    (temporario / "bin").mkdir(parents=True)
    root = f"sleuthkit-{VERSAO}-win32"
    with zipfile.ZipFile(arquivo) as z:
        for item in z.infolist():
            partes = item.filename.split("/")
            if item.is_dir() or partes[0] != root or any(p in ("", ".", "..") or "\\" in p or ":" in p for p in partes):
                continue
            nome = partes[-1].lower()
            if len(partes) == 3 and partes[1] == "bin" and (nome in EXES or nome.endswith(".dll")):
                alvo = temporario / "bin" / partes[-1]
            elif any(p.lower().startswith(("license", "copying", "notice", "copyright", "readme")) for p in partes[1:]):
                alvo = temporario / "avisos" / Path(*partes[1:])
            else:
                continue
            alvo.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as entrada, alvo.open("xb") as saida:
                shutil.copyfileobj(entrada, saida)
    if not all((temporario / "bin" / x).is_file() for x in EXES):
        raise RuntimeError("Executáveis TSK ausentes.")
    shutil.copy2(fonte, temporario / FONTE)
    (temporario / "LEIA-ME.txt").write_text(
        f"The Sleuth Kit {VERSAO} — ferramentas externas não modificadas, chamadas internamente.\n"
        f"Distribuição e código-fonte correspondentes: {BASE}\n"
        "Consulte os avisos e licenças originais no pacote e no código-fonte incluído.\n",
        encoding="utf-8")
    shutil.rmtree(destino, ignore_errors=True)
    temporario.rename(destino)
    print("TSK preparado e conferido.")


if __name__ == "__main__":
    preparar()
