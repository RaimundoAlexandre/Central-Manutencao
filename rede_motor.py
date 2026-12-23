"""Diagnóstico Windows e NDT7 integrado; nenhuma rede é acessada na importação."""
import asyncio
import json
import math
import os
import statistics
import time
from urllib.parse import urlsplit
from urllib.request import urlopen

LOCATE="https://locate.measurementlab.net/v2/nearest/ndt/ndt7"
PROTOCOLO="net.measurementlab.ndt.v7"
PRIVACIDADE="https://www.measurementlab.net/privacy/"
DESTINO="1.1.1.1"

def diagnosticar():
    """Consulta configuração, gateway, DNS e ICMP com prazos limitados.
    Falha ICMP não equivale à falta de Internet; sondas externas são explícitas.
    """
    from sistema import read_json
    dados=read_json(r"""
    $i=@(Get-NetIPConfiguration | Where-Object {$_.NetAdapter.Status -eq 'Up'})
    $g=@($i | ForEach-Object {$_.IPv4DefaultGateway.NextHop} | Where-Object {$_} | Select-Object -Unique)
    if (!$g.Count) {$g=@($i | ForEach-Object {$_.IPv6DefaultGateway.NextHop} | Where-Object {$_} | Select-Object -Unique)}
    function Provar([string]$hostAlvo) {
      $p=New-Object System.Net.NetworkInformation.Ping
      try {
        @(1..4 | ForEach-Object {
          try {$r=$p.Send($hostAlvo,800);if ($r.Status -eq 'Success') {[double]$r.RoundtripTime} else {$null}}
          catch {$null}
        })
      } finally {$p.Dispose()}
    }
    $gateway=if ($g.Count -eq 1) {$g[0]} else {''}
    $local=@();if ($gateway) {$local=@(Provar $gateway)}
    $externo=@(Provar '1.1.1.1')
    $dns=$false
    try {$dns=@(Resolve-DnsName 'www.microsoft.com' -DnsOnly -QuickTimeout -ErrorAction Stop | Where-Object {$_.IPAddress}).Count -gt 0} catch {}
    [pscustomobject]@{
      ativas=$i.Count; gateways=$g.Count; gateway=[string]$gateway
      dns_configurado=(@($i.DNSServer | Where-Object {$_.ServerAddresses}).Count -gt 0)
      dns=$dns; local=$local; externo=$externo
    } | ConvertTo-Json -Compress -Depth 5
    """)
    if not isinstance(dados,dict):raise RuntimeError("Diagnóstico indisponível.")
    dados["local"]=sondas(dados.get("local"))
    dados["externo"]=sondas(dados.get("externo"))
    return dados

def sondas(valores):
    """Calcula latência e perda somente nas quatro tentativas solicitadas."""
    if not isinstance(valores,list) or len(valores)!=4:return None
    ok=[float(v) for v in valores if type(v) in (int,float) and math.isfinite(v) and v>=0]
    return {"ping":statistics.mean(ok) if ok else None,"perda":100*(4-len(ok))/4,
            "jitter":statistics.mean(abs(a-b) for a,b in zip(ok,ok[1:])) if len(ok)>1 else None}

def recomenda_dns(d):
    """Limitado a suspeita de DNS quando há configuração e IP externo responde."""
    return bool(d and d.get("dns_configurado") and not d.get("dns") and d.get("externo") and d["externo"]["ping"] is not None)

def otimizar_dns():
    """Limpa somente cache DNS e repete as mesmas sondas; não muda servidores."""
    from sistema import ps
    antes=diagnosticar()
    if not recomenda_dns(antes):return antes,antes,False
    ps("Clear-DnsClientCache",timeout=15)
    return antes,diagnosticar(),True

def servidor_seguro(row):
    """Aceita somente endpoints NDT7 TLS oficiais e portas HTTPS padrão."""
    if not isinstance(row,dict):return None
    machine=row.get("machine")
    if not isinstance(machine,str) or not machine.endswith(".measurement-lab.org"):return None
    urls=row.get("urls")
    if not isinstance(urls,dict):return None
    resultado={}
    for modo in ("download","upload"):
        url=urls.get("wss:///ndt/v7/"+modo)
        if not isinstance(url,str) or len(url)>8192:return None
        try:
            u=urlsplit(url)
            if (u.scheme!="wss" or not u.hostname or not u.hostname.endswith(".measurement-lab.org")
                or u.hostname not in (machine,"ndt-"+machine) or u.username or u.password
                or u.port not in (None,443) or u.path!="/ndt/v7/"+modo or not u.query or u.fragment):return None
        except ValueError:return None
        resultado[modo]=url
    loc=row.get("location") or {}
    if not isinstance(loc,dict):loc={}
    return dict(machine=machine, cidade=str(loc.get("city") or "Local não informado")[:100],
                pais=str(loc.get("country") or "")[:10],**resultado)

def servidores():
    """Descoberta oficial, com tamanho limitado e tokens mantidos só em memória."""
    with urlopen(LOCATE,timeout=10) as r:
        if urlsplit(r.geturl()).hostname!="locate.measurementlab.net":raise RuntimeError("Descoberta redirecionada.")
        raw=r.read(512*1024+1)
    if len(raw)>512*1024:raise RuntimeError("Resposta de descoberta excede o limite.")
    dados=json.loads(raw)
    rows=dados.get("results",[]) if isinstance(dados,dict) else []
    alvos=[p for row in rows[:100] if (p:=servidor_seguro(row))]
    if not alvos:raise RuntimeError("Nenhum servidor M-Lab disponível.")
    return alvos

def medida(msg):
    """Interpreta apenas medidas válidas: bytes e microssegundos dão Mbps."""
    try:
        d=json.loads(msg);a=d.get("AppInfo") or {};tcp=d.get("TCPInfo") or {}
        n=a.get("NumBytes");t=a.get("ElapsedTime");rtt=tcp.get("MinRTT")
        Mbps=n*8/t if type(n) is int and n>=0 and type(t) is int and t>0 else None
        return Mbps,t if Mbps is not None else 0,rtt/1000 if type(rtt) is int and rtt>0 else None
    except (ValueError,TypeError,AttributeError,OverflowError):return None,0,None

async def _teste(url,modo,emitir,cancelar):
    """Uma conexão NDT7, com leitura/condução concorrentes no upload.
    Resultado de download usa bytes recebidos; upload usa medidas do receptor.
    """
    from websockets.asyncio.client import connect
    from websockets.exceptions import ConnectionClosedOK
    inicio=0.;ultimo=0.;bytes_=0;taxa=None;tempo=0;latencia=None;last_data=0.
    async with asyncio.timeout(23):
        async with connect(url,subprotocols=[PROTOCOLO],compression=None,ping_interval=None,
                           open_timeout=8,close_timeout=2,max_size=16*2**20,max_queue=8) as ws:
            if ws.subprotocol!=PROTOCOLO:raise RuntimeError("Servidor não negociou NDT7.")
            inicio=time.monotonic()
            async def receber():
                nonlocal ultimo,bytes_,taxa,tempo,latencia,last_data
                while not cancelar.is_set():
                    try:msg=await asyncio.wait_for(ws.recv(),timeout=.5)
                    except TimeoutError:
                        if time.monotonic()-inicio>13:raise RuntimeError("Tempo do teste excedido.")
                        continue
                    except ConnectionClosedOK:return
                    agora=time.monotonic()
                    if agora-inicio>13:raise RuntimeError("Tempo do teste excedido.")
                    if isinstance(msg,bytes):
                        if modo!="download":raise RuntimeError("Resposta inesperada.")
                        bytes_+=len(msg);last_data=agora
                    else:
                        m,t,r=medida(msg)
                        if m is not None and t>=tempo:taxa,tempo=m,t
                        if r is not None:latencia=r if latencia is None else min(latencia,r)
                    if agora-ultimo>=.15:
                        v=bytes_*8/max(.001,agora-inicio)/1e6 if modo=="download" else taxa
                        if v is not None:emitir(modo,v,latencia)
                        ultimo=agora
            async def enviar():
                bloco=os.urandom(256*1024)
                try:
                    while not cancelar.is_set() and time.monotonic()-inicio<10:
                        await ws.send(bloco)
                        # Mesmo quando o buffer não bloqueia, permite processar as mensagens do receptor.
                        await asyncio.sleep(0)
                except ConnectionClosedOK:return
                await ws.close()
            if modo=="upload":
                async with asyncio.TaskGroup() as tg:
                    tg.create_task(receber());tg.create_task(enviar())
            else:await receber()
            if cancelar.is_set():raise InterruptedError("Teste cancelado.")
            if modo=="download":
                duracao=last_data-inicio
                if not bytes_ or duracao<2:raise RuntimeError("Amostra de download insuficiente.")
                taxa=bytes_*8/duracao/1e6
            elif taxa is None or tempo<2_000_000:raise RuntimeError("Servidor não confirmou amostra de upload suficiente.")
            emitir(modo,taxa,latencia)
            return taxa,latencia

def medir(alvo,emitir,cancelar):
    """Revalida endpoints e mede download seguido de upload; não expõe tokens."""
    async def ambos():
        d,p=await _teste(alvo["download"],"download",emitir,cancelar)
        if cancelar.is_set():raise InterruptedError("Teste cancelado.")
        emitir("upload",0,None)
        u,q=await _teste(alvo["upload"],"upload",emitir,cancelar)
        return dict(download=d,upload=u,ping=p if p is not None else q,machine=alvo["machine"])
    try:return asyncio.run(ambos())
    except InterruptedError:raise
    except Exception:
        if cancelar.is_set():raise InterruptedError("Teste cancelado.") from None
        raise RuntimeError("Teste incompleto. Confira a conexão ou escolha outro servidor M-Lab.") from None
