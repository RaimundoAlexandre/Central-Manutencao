"""Atualização por GitHub Releases; sem serviços extras ou chaves de API."""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit, quote
from urllib.request import Request, HTTPRedirectHandler, build_opener

from versao import VERSION, REPO, SETUP_NAME

API = f"https://api.github.com/repos/{REPO}/releases/latest"
HOSTS = {"api.github.com", "github.com", "release-assets.githubusercontent.com",
         "objects.githubusercontent.com", "github-releases.githubusercontent.com"}
LIMIT = 1024 * 1024 * 1024


class AtualizacaoErro(RuntimeError):
    pass


class Cancelada(AtualizacaoErro):
    pass


def _url_segura(url):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname not in HOSTS or p.username or p.password or p.port not in (None, 443):
        raise AtualizacaoErro("Endereço de download não autorizado.")


class RedirectSeguro(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _url_segura(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _abrir(url):
    _url_segura(url)
    req = Request(url, headers={"User-Agent": f"WinOptimus/{VERSION}", "Accept": "application/vnd.github+json" if url == API else "*/*"})
    return build_opener(RedirectSeguro()).open(req, timeout=25)


def _ler(url, limite):
    with _abrir(url) as r:
        data = r.read(limite + 1)
    if len(data) > limite:
        raise AtualizacaoErro("Resposta do GitHub excede o limite.")
    return data


def versao_numerica(v):
    m = re.fullmatch(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})", v)
    if not m:
        raise AtualizacaoErro("Versão publicada inválida. Use o formato v1.3.2.")
    return tuple(map(int, m.groups()))


@dataclass(frozen=True)
class Release:
    tag: str
    notas: str
    url: str
    tamanho: int
    sha256: str


def interpretar_release(d, atual=VERSION):
    if not isinstance(d, dict) or d.get("draft") or d.get("prerelease"):
        raise AtualizacaoErro("Não há uma versão estável publicada.")
    tag = d.get("tag_name")
    if not isinstance(tag, str):
        raise AtualizacaoErro("Versão indisponível.")
    if versao_numerica(tag) <= versao_numerica(atual):
        return None
    assets = d.get("assets", [])
    a = next((a for a in assets if a.get("name") == SETUP_NAME and a.get("state") == "uploaded"), None)
    if not a:
        raise AtualizacaoErro("A nova versão ainda não possui o instalador oficial.")
    base = f"https://github.com/{REPO}/releases/download/{quote(tag, safe='')}/"
    url = a.get("browser_download_url")
    if url != base + SETUP_NAME:
        raise AtualizacaoErro("O instalador não pertence ao repositório oficial.")
    size = a.get("size")
    if type(size) is not int or not 0 < size <= LIMIT:
        raise AtualizacaoErro("Tamanho inválido do instalador.")
    digest = a.get("digest") or ""
    if digest:
        if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
            raise AtualizacaoErro("Hash SHA-256 inválido na publicação.")
        sha = digest.split(":", 1)[1].lower()
    else:
        h = next((x for x in assets if x.get("name") == SETUP_NAME + ".sha256"
                  and x.get("state") == "uploaded"), None)
        if not h or h.get("browser_download_url") != base + SETUP_NAME + ".sha256":
            raise AtualizacaoErro("O GitHub não forneceu o hash de integridade.")
        raw = _ler(h["browser_download_url"], 4096).decode("utf-8-sig").strip()
        m = re.fullmatch(r"([a-fA-F0-9]{64})[ \t]+\*?"+re.escape(SETUP_NAME), raw)
        if not m:
            raise AtualizacaoErro("Arquivo SHA-256 inválido.")
        sha = m.group(1).lower()
    return Release(tag, str(d.get("body") or "Sem notas de lançamento.")[:20000], url, size, sha)


def consultar():
    try:
        return interpretar_release(json.loads(_ler(API, 2*1024*1024)))
    except HTTPError as e:
        if e.code == 404:
            raise AtualizacaoErro("Nenhuma versão estável foi publicada no GitHub ainda.") from e
        if e.code in (403, 429):
            raise AtualizacaoErro("O GitHub limitou a consulta. Tente novamente mais tarde.") from e
        raise AtualizacaoErro(f"Falha na consulta ao GitHub (HTTP {e.code}).") from e
    except (OSError, ValueError) as e:
        raise AtualizacaoErro("Não foi possível consultar o GitHub. Verifique a conexão.") from e


def baixar(release, progresso, cancelar):
    pasta = Path(tempfile.mkdtemp(prefix="WinOptimus-Update-"))
    arquivo = pasta / SETUP_NAME
    h = hashlib.sha256()
    total = 0
    try:
        with _abrir(release.url) as r, arquivo.open("xb") as f:
            while True:
                if cancelar.is_set():
                    raise Cancelada("Download cancelado. Nenhuma alteração foi realizada.")
                b = r.read(1024*1024)
                if not b:
                    break
                total += len(b)
                if total > release.tamanho:
                    raise AtualizacaoErro("O tamanho do instalador não corresponde à publicação.")
                h.update(b)
                f.write(b)
                progresso(total, release.tamanho)
        if cancelar.is_set():
            raise Cancelada("Download cancelado. Nenhuma alteração foi realizada.")
        if total != release.tamanho or h.hexdigest() != release.sha256:
            raise AtualizacaoErro("Verificação de integridade falhou. O instalador não será executado.")
        with arquivo.open("rb") as f:
            if f.read(2) != b"MZ":
                raise AtualizacaoErro("O arquivo não é um executável Windows válido.")
        return arquivo
    except BaseException:
        shutil.rmtree(pasta, ignore_errors=True)
        raise


def executar_apos_fechar(arquivo, release, root):
    """O processo nativo aguarda a saída do aplicativo e executa o mesmo instalador."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        raise AtualizacaoErro("A instalação automática exige o WinOptimus compilado.")
    exe = Path(root) / "WinOptimus.exe"
    if not exe.is_file():
        raise AtualizacaoErro("Instalação atual não encontrada.")
    ps = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    def lit(s):
        return "'" + str(s).replace("'", "''") + "'"
    # Os caminhos são literais, o hash é reconferido após fechar o processo.
    script = f"""
$ErrorActionPreference = 'Stop'
$installer = {lit(arquivo)}
$expected = {lit(release.sha256)}
$root = {lit(root)}
$app = {lit(exe)}
$parentId = {os.getpid()}
Add-Type -AssemblyName System.Windows.Forms
$closed = $false
try {{
  $p = Get-Process -Id $parentId -ErrorAction SilentlyContinue
  if ($p) {{ $p.WaitForExit(60000) | Out-Null }}
  if (Get-Process -Id $parentId -ErrorAction SilentlyContinue) {{ throw 'O aplicativo não foi encerrado. Tente novamente.' }}
  $closed = $true
  if ((Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) {{ throw 'Falha de integridade do instalador.' }}
  $arg = '/SILENT /NORESTART /NORESTARTAPPLICATIONS /SUPPRESSMSGBOXES /DIR="' + $root + '" /WINOPTIMUSUPDATE=1'
  $setup = Start-Process -FilePath $installer -ArgumentList $arg -Wait -PassThru
  if ($setup.ExitCode -ne 0) {{ throw ('Instalação não concluída (código ' + $setup.ExitCode + ').') }}
}} catch {{
  [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Atualização WinOptimus', 'OK', 'Warning') | Out-Null
}} finally {{
  if ($closed -and (Test-Path -LiteralPath $app)) {{
    try {{ Start-Process -FilePath $app -WorkingDirectory $root }} catch {{
      [System.Windows.Forms.MessageBox]::Show('Abra o WinOptimus pelo atalho.', 'WinOptimus') | Out-Null
    }}
  }}
  Remove-Item -LiteralPath $installer -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath (Split-Path -Parent $installer) -ErrorAction SilentlyContinue
}}
"""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    subprocess.Popen([str(ps), "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
                      "-EncodedCommand", encoded], creationflags=subprocess.CREATE_NO_WINDOW,
                     close_fds=True, cwd=str(root))

# A partir de 1.3.3, o instalador completo não é usado pelo atualizador.
@dataclass(frozen=True)
class IncrementalRelease:
    tag: str
    notas: str
    tamanho: int
    manifesto: bytes
    sha256: str

def consultar_incremental(root):
    from incremental import MANIFEST, MAX_MANIFEST, parse, plan
    try:
        d=json.loads(_ler(API, 4*1024**2))
        if not isinstance(d,dict):raise AtualizacaoErro("Resposta inválida do GitHub.")
        if d.get("draft") or d.get("prerelease"): raise AtualizacaoErro("Versão estável indisponível.")
        tag=d["tag_name"]
        if not isinstance(tag,str) or not re.fullmatch(r"v\d{1,6}\.\d{1,6}\.\d{1,6}",tag):raise AtualizacaoErro("Identificador de versão inválido.")
        if versao_numerica(tag)<=versao_numerica(VERSION): return None
        base=f"https://github.com/{REPO}/releases/download/{quote(tag,safe='')}/"
        if not isinstance(d.get("assets"),list):raise AtualizacaoErro("Lista de arquivos inválida.")
        a=next((a for a in d["assets"] if isinstance(a,dict) and a.get("name")==MANIFEST and a.get("state")=="uploaded"),None)
        if not a or a.get("browser_download_url")!=base+MANIFEST:
            raise AtualizacaoErro("Não há manifesto incremental compatível. Nenhum arquivo foi alterado.")
        digest=a.get("digest") or ""
        if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}",digest):
            raise AtualizacaoErro("O GitHub não forneceu o hash autenticado do manifesto.")
        raw=_ler(base+MANIFEST,MAX_MANIFEST)
        sha=hashlib.sha256(raw).hexdigest()
        if sha!=digest[7:].lower(): raise AtualizacaoErro("Integridade do manifesto inválida.")
        m=parse(raw,tag)
        needed=plan(root,m)
        size=sum({f["blob"]:f["packed"] for f in needed}.values())
        return IncrementalRelease(tag,str(d.get("body") or "")[:20000],size,raw,sha)
    except AtualizacaoErro: raise
    except (OSError,ValueError,KeyError,TypeError) as e:
        raise AtualizacaoErro("Não foi possível verificar a atualização incremental: "+str(e)) from e

def baixar_incremental(release, root, progresso, cancelar):
    from incremental import stage, parse
    if hashlib.sha256(release.manifesto).hexdigest()!=release.sha256:
        raise AtualizacaoErro("Manifesto alterado antes do download.")
    parse(release.manifesto,release.tag)
    base=f"https://github.com/{REPO}/releases/download/{quote(release.tag,safe='')}/"
    def fetch(f, report):
        data=bytearray()
        with _abrir(base+"file-"+f["blob"]+".bin") as r:
            while True:
                if cancelar.is_set(): raise Cancelada("Download cancelado.")
                b=r.read(256*1024)
                if not b: break
                data.extend(b)
                report(len(data))
                if len(data)>f["packed"]: raise AtualizacaoErro("Tamanho incorreto do arquivo.")
        return data
    # Impede que um preparador altere o slot enquanto outro auxiliar o ativa.
    from aplicar_incremental import Mutex
    with Mutex():
        return stage(root,release.manifesto,fetch,progresso,cancelar)
