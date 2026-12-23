"""Download e execução do instalador legado Microsoft, sem binários de terceiros."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from sistema import ps

URL="https://download.microsoft.com/download/1/7/1/1718CCC4-6315-4D8E-9543-8E28A4E18C4C/dxwebsetup.exe"
LIMITE=20*1024*1024

def oficial(url):
    """Restringe a transferência a HTTPS e ao host oficial do download."""
    u=urlsplit(url)
    return u.scheme=="https" and u.hostname=="download.microsoft.com" and u.port in (None,443) and not u.username and not u.password

class Redirecionar(HTTPRedirectHandler):
    """Não permite redirecionar a instalação para um domínio de terceiros."""
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not oficial(newurl):raise RuntimeError("Redirecionamento do download recusado.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def instalar(progresso=lambda *_:None):
    """Baixa somente após confirmação, valida assinatura e aguarda o instalador oficial."""
    with TemporaryDirectory(prefix="WinOptimus-DirectX-") as pasta:
        destino=Path(pasta)/"dxwebsetup.exe"
        progresso(0,3,"Baixar instalador da Microsoft")
        opener=build_opener(Redirecionar())
        with opener.open(Request(URL,headers={"User-Agent":"WinOptimus"}),timeout=30) as resp,destino.open("xb") as f:
            if not oficial(resp.geturl()):raise RuntimeError("Origem recusada.")
            total=0
            while True:
                bloco=resp.read(65536)
                if not bloco:break
                total+=len(bloco)
                if total>LIMITE:raise RuntimeError("Instalador acima do limite esperado.")
                f.write(bloco)
        if total<1024:raise RuntimeError("Instalador incompleto.")
        progresso(1,3,"Validar assinatura Microsoft")
        caminho=str(destino).replace("'","''")
        # Assinatura validada pelo Windows, incluindo cadeia de confiança.
        val=ps(f"$s=Get-AuthenticodeSignature -LiteralPath '{caminho}';if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '(?i)(^|,\\s*)CN=Microsoft Corporation(,|$)'){{throw 'Assinatura Microsoft inválida.'}}; 'OK'",30)
        if val.strip()!="OK":raise RuntimeError("Não foi possível validar o instalador.")
        progresso(2,3,"Instalação oficial (aceite os termos na janela Microsoft)")
        raw=ps(f"$s=Get-AuthenticodeSignature -LiteralPath '{caminho}';if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '(?i)(^|,\\s*)CN=Microsoft Corporation(,|$)'){{throw 'Assinatura alterada.'}};$p=Start-Process -FilePath '{caminho}' -Wait -PassThru -WorkingDirectory '{str(destino.parent).replace(chr(39),chr(39)*2)}';$p.ExitCode",1800)
        if raw.strip()!="0":raise RuntimeError("Instalador não confirmou conclusão: "+raw)
        return "Executado","Instalador legado retornou código 0. A versão moderna do DirectX continua mantida pelo Windows."

