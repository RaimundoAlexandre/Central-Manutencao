"""Instala bibliotecas legadas Microsoft, com assinatura e verificação posterior."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
import time
from sistema import ps,SYS

# Link do Centro de Download Microsoft (id=8109), redistribuível completo.
URL="https://download.microsoft.com/download/8/4/a/84a35bf1-dafe-4ae8-82af-ad2ae20b6b14/directx_Jun2010_redist.exe"
LIMITE=120*1024*1024
LEGADO={"D3DX9":"d3dx9_43.dll","D3DX11":"d3dx11_43.dll",
        "XAudio 2.7":"XAudio2_7.dll","XInput 1.3":"xinput1_3.dll"}

def oficial(url):
    """Restringe a transferência a HTTPS e ao host oficial do download."""
    u=urlsplit(url)
    return u.scheme=="https" and u.hostname=="download.microsoft.com" and u.port in (None,443) and not u.username and not u.password

class Redirecionar(HTTPRedirectHandler):
    """Não permite redirecionamento para domínios não autorizados."""
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not oficial(newurl):raise RuntimeError("Redirecionamento do download recusado.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def presentes():
    """Verifica DLLs representativas nas arquiteturas disponíveis; não testa a GPU."""
    pastas=[SYS]
    wow=SYS.parent/"SysWOW64"
    if wow.is_dir():pastas.append(wow)
    return {nome:all((p/arquivo).is_file() for p in pastas) for nome,arquivo in LEGADO.items()}

def literal(v):
    return "'"+str(v).replace("'","''")+"'"

def executar_assinado(exe,args,timeout):
    """Valida assinatura antes de executar; retorna o código real do processo."""
    alvo=literal(exe)
    # Seleciona o módulo da própria versão do PowerShell: o PSModulePath
    # herdado do PowerShell 7 pode apontar para uma DLL incompatível com 5.1.
    script=("Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Security/Microsoft.PowerShell.Security.psd1') -ErrorAction Stop;"
        f"$s=Get-AuthenticodeSignature -LiteralPath {alvo};"
        "if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '(?i)(^|,\\s*)CN=Microsoft Corporation(,|$)'){throw 'Assinatura Microsoft inválida.'};"
        f"$p=Start-Process -FilePath {alvo} -ArgumentList {literal(args)} -Wait -PassThru -WorkingDirectory {literal(exe.parent)} -WindowStyle Hidden; $p.ExitCode")
    raw=ps(script,timeout).strip()
    try:return int(raw)
    except ValueError:raise RuntimeError("Código de retorno indisponível: "+raw[:100]) from None

def verificar_resultado(codigo,antes,depois):
    """Não confunde arquivos presentes antes da execução com instalação bem-sucedida."""
    faltando=[n for n,ok in depois.items() if not ok]
    novos=[n for n,ok in depois.items() if ok and not antes.get(n)]
    if codigo==0 and not faltando:return "Concluído","Componentes representativos verificados após a instalação."
    if codigo==3010:return "Reinicialização necessária","O instalador solicitou reinicialização. Verifique os componentes novamente após reiniciar."
    if codigo in (1602,1223):return "Cancelado","O instalador informou cancelamento."
    if codigo==0:return "Parcial","Instalador concluído, mas não foi possível confirmar: "+", ".join(faltando)
    return "Não confirmado",f"Código do instalador: {codigo} (0x{codigo & 0xffffffff:08X}). "+(
        "Componentes encontrados após a execução: "+", ".join(novos)+". " if novos else "")+(
        "Ainda ausentes: "+", ".join(faltando) if faltando else "Os componentes representativos estão presentes; o resultado da instalação permanece não confirmado.")

def instalar(progresso=lambda *_:None):
    """Baixa, extrai e executa DXSETUP /silent; consulta as DLLs após o retorno."""
    antes=presentes()
    with TemporaryDirectory(prefix="WinOptimus-DirectX-") as pasta:
        raiz=Path(pasta);destino=raiz/"directx_Jun2010_redist.exe";extra=raiz/"extraido";extra.mkdir()
        progresso(0,0,"Baixando o redistribuível oficial (~96 MB)")
        opener=build_opener(Redirecionar());inicio=time.monotonic()
        with opener.open(Request(URL,headers={"User-Agent":"WinOptimus"}),timeout=30) as resp,destino.open("xb") as f:
            if not oficial(resp.geturl()):raise RuntimeError("Origem recusada.")
            total=0
            while True:
                bloco=resp.read(65536)
                if not bloco:break
                total+=len(bloco)
                if total>LIMITE or time.monotonic()-inicio>600:raise RuntimeError("Download acima do limite esperado.")
                f.write(bloco)
        if total<80*1024*1024:raise RuntimeError("Redistribuível incompleto.")
        progresso(0,0,"Validando assinatura e extraindo pacote")
        codigo=executar_assinado(destino,f'/Q /C /T:"{extra}"',300)
        setup=extra/"DXSETUP.exe"
        if codigo!=0 or not setup.is_file():raise RuntimeError(f"Extração não confirmada: {codigo}.")
        progresso(0,0,"Instalando componentes legados (modo silencioso)")
        codigo=executar_assinado(setup,"/silent",900)
        progresso(0,0,"Verificando bibliotecas instaladas")
        return verificar_resultado(codigo,antes,presentes())
