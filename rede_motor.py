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

def diagnosticar(progresso=None):
    """Consulta configuração, gateway, DNS e ICMP com prazos limitados.
    Falha ICMP não equivale à falta de Internet; sondas externas são explícitas.
    """
    from sistema import read_json
    if progresso:progresso("Consultando adaptadores, gateway, DNS e sondas",0,1)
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
    $rota=$null;$adaptador=$null;$rss=$null;$tcp=$null;$lso=$null;$checksum=$null;$buffers=$null;$mtu=$null;$estat=$null;$id=$null;$delta=$null
    try {
      $rota=Find-NetRoute -RemoteIPAddress '1.1.1.1' | Where-Object {$_.PSObject.Properties['InterfaceIndex'] -and $_.PSObject.Properties['NextHop']} | Select-Object -First 1
      if($rota){
        $adaptador=Get-NetAdapter -InterfaceIndex $rota.InterfaceIndex -ErrorAction Stop
        $id=[string]$adaptador.InterfaceGuid
        if($adaptador.HardwareInterface){
          try {$rss=(Get-NetAdapterRss -Name $adaptador.Name -ErrorAction Stop).Enabled} catch {}
          try {$lso=Get-NetAdapterLso -Name $adaptador.Name -ErrorAction Stop | Select-Object IPv4Enabled,IPv6Enabled} catch {}
          try {$checksum=Get-NetAdapterChecksumOffload -Name $adaptador.Name -ErrorAction Stop | Select-Object IpIPv4Enabled,TcpIPv4Enabled,TcpIPv6Enabled,UdpIPv4Enabled,UdpIPv6Enabled} catch {}
          try {$buffers=@(Get-NetAdapterAdvancedProperty -Name $adaptador.Name -ErrorAction Stop | Where-Object {$_.RegistryKeyword -in '*ReceiveBuffers','*TransmitBuffers'} | Select-Object RegistryKeyword,RegistryValue)} catch {}
        }
        try {$mtu=(Get-NetIPInterface -InterfaceIndex $rota.InterfaceIndex -AddressFamily IPv4 -ErrorAction Stop).NlMtu} catch {}
        try {$estat=Get-NetAdapterStatistics -Name $adaptador.Name -ErrorAction Stop} catch {}
      }
    } catch {}
    try {$tcp=Get-NetTCPSetting -SettingName Internet -ErrorAction Stop | Select-Object @{n="AutoTuningLevelLocal";e={[string]$_.AutoTuningLevelLocal}},@{n="AutoTuningLevelGroupPolicy";e={[string]$_.AutoTuningLevelGroupPolicy}},@{n="AutoTuningLevelEffective";e={[string]$_.AutoTuningLevelEffective}}} catch {}
    $externo=@(Provar '1.1.1.1')
    if($estat){
      try {
        $fim=Get-NetAdapterStatistics -Name $adaptador.Name -ErrorAction Stop
        $delta=($fim.ReceivedPacketErrors-$estat.ReceivedPacketErrors)+($fim.OutboundPacketErrors-$estat.OutboundPacketErrors)+($fim.ReceivedDiscardedPackets-$estat.ReceivedDiscardedPackets)+($fim.OutboundDiscardedPackets-$estat.OutboundDiscardedPackets)
        if($delta -lt 0){$delta=$null}
      } catch {}
    }
    $dns=$false
    try {$dns=@(Resolve-DnsName 'www.microsoft.com' -DnsOnly -QuickTimeout -ErrorAction Stop | Where-Object {$_.IPAddress}).Count -gt 0} catch {}
    [pscustomobject]@{
      ativas=$i.Count; gateways=$g.Count; gateway=[string]$gateway
      dns_configurado=(@($i.DNSServer | Where-Object {$_.ServerAddresses}).Count -gt 0)
      dns=$dns; local=$local; externo=$externo
      adaptador=$id; velocidade=[string]$adaptador.LinkSpeed; rss=$rss; mtu=$mtu; erros_delta=$delta
      tcp=$tcp; lso=$lso; checksum=$checksum; buffers=$buffers
    } | ConvertTo-Json -Compress -Depth 5
    """)
    if not isinstance(dados,dict):raise RuntimeError("Diagnóstico indisponível.")
    dados["local"]=sondas(dados.get("local"))
    dados["externo"]=sondas(dados.get("externo"))
    if progresso:progresso("Diagnóstico concluído",1,1)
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

def recomendacoes(d):
    """Não sugere ajustes arbitrários; exige indicação explícita do Windows."""
    if not d:return []
    a=[]
    if recomenda_dns(d):a.append("dns")
    tcp=d.get("tcp") or {}
    # Não sobrepõe configuração definida por política nem ajuste deliberado.
    if (tcp.get("AutoTuningLevelLocal") in ("Disabled","Restricted","HighlyRestricted")
            and tcp.get("AutoTuningLevelGroupPolicy")=="NotConfigured"
            and tcp.get("AutoTuningLevelEffective")==tcp.get("AutoTuningLevelLocal")):
        a.append("tcp")
    if d.get("adaptador") and d.get("rss") is False:a.append("rss")
    return a

def diario_rede():
    """Registro persistente e restrito aos ajustes suportados."""
    from sistema import DATA
    p=DATA/"reversao-rede.json"
    if not p.exists():return []
    dados=json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(dados,list) or any(not isinstance(x,list) or len(x)!=2 or x[0] not in ("tcp","rss") or not isinstance(x[1],str) for x in dados):
        raise ValueError("Registro de reversão inválido.")
    return [tuple(x) for x in dados]

def salvar_rede(dados):
    """Substituição atômica: não altera configuração sem backup salvo."""
    from sistema import DATA
    DATA.mkdir(exist_ok=True)
    p=DATA/"reversao-rede.json";tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados),encoding="utf-8");os.replace(tmp,p)

def otimizar_rede(revisado):
    """Revalida diagnóstico e aplica apenas ajustes explicitamente revisados.
    TCP e RSS guardam seus valores em disco antes da alteração.
    """
    from sistema import ps
    from disco_operacoes import literal
    antes=diagnosticar();aplicados=[];falhas=[];reverter=diario_rede()
    for acao in recomendacoes(antes):
        if acao not in recomendacoes(revisado):continue
        try:
            if acao=="dns":ps("Clear-DnsClientCache",timeout=15)
            elif acao=="tcp":
                if antes.get("tcp")!=revisado.get("tcp"):continue
                antigo=antes["tcp"]["AutoTuningLevelLocal"].lower()
                # netsh retorna código próprio: PowerShell não o propaga automaticamente.
                if any(x[0]=="tcp" for x in reverter):continue
                novo=reverter+[("tcp",antigo)];salvar_rede(novo);reverter=novo
                ps(f"$t=Get-NetTCPSetting -SettingName Internet;if([string]$t.AutoTuningLevelLocal -ne {literal(antigo)} -or [string]$t.AutoTuningLevelGroupPolicy -ne 'NotConfigured'){{throw 'TCP alterado.'}};netsh interface tcp set global autotuninglevel=normal; if($LASTEXITCODE -ne 0){{throw 'Ajuste TCP recusado.'}}",timeout=15)
            elif acao=="rss":
                if antes.get("adaptador")!=revisado.get("adaptador"):continue
                id=literal(antes["adaptador"])
                if ("rss",antes["adaptador"]) in reverter:continue
                novo=reverter+[("rss",antes["adaptador"])];salvar_rede(novo);reverter=novo
                ps(f"$a=@(Get-NetAdapter | Where-Object {{[string]$_.InterfaceGuid -eq {id}}});if($a.Count -ne 1 -or -not $a[0].HardwareInterface){{throw 'Adaptador alterado.'}};$rss=Get-NetAdapterRss -Name ([WildcardPattern]::Escape($a[0].Name));if($rss.Enabled -ne $false){{throw 'RSS alterado.'}};Enable-NetAdapterRss -Name ([WildcardPattern]::Escape($a[0].Name)) -NoRestart -ErrorAction Stop",timeout=20)
            aplicados.append(acao)
        except Exception:falhas.append(acao)
    try:depois=diagnosticar()
    except Exception:depois=None
    if depois:
        for acao in list(aplicados):
            if (acao=="tcp" and (depois.get("tcp") or {}).get("AutoTuningLevelEffective")!="Normal") or (acao=="rss" and depois.get("rss") is not True):
                aplicados.remove(acao);falhas.append(acao)
    return antes,depois,aplicados,falhas,reverter

def desfazer_rede(registro):
    """Restaura somente valores previamente alterados, sem modificar outra interface."""
    from sistema import ps
    from disco_operacoes import literal
    if diario_rede()!=registro:raise ValueError("Registro alterado; reabra o painel.")
    pendentes=[]
    for acao,valor in registro:
        try:
            if acao=="tcp" and valor in ("disabled","restricted","highlyrestricted"):
                ps(f"$t=Get-NetTCPSetting -SettingName Internet;if([string]$t.AutoTuningLevelLocal -ne 'Normal' -or [string]$t.AutoTuningLevelGroupPolicy -ne 'NotConfigured'){{throw 'TCP alterado externamente.'}};netsh interface tcp set global autotuninglevel={valor};if($LASTEXITCODE -ne 0){{throw 'Reversão TCP recusada.'}}",timeout=15)
            elif acao=="rss":
                ps(f"$a=@(Get-NetAdapter | Where-Object {{[string]$_.InterfaceGuid -eq {literal(valor)}}});if($a.Count -ne 1){{throw 'Adaptador indisponível.'}};Disable-NetAdapterRss -Name ([WildcardPattern]::Escape($a[0].Name)) -NoRestart -ErrorAction Stop",timeout=20)
        except Exception:pendentes.append((acao,valor))
    salvar_rede(pendentes)
    return pendentes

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

def medida(msg,modo=None):
    """Interpreta apenas medidas válidas: bytes e microssegundos dão Mbps."""
    try:
        d=json.loads(msg);a=d.get("AppInfo") or {};tcp=d.get("TCPInfo") or {}
        n=a.get("NumBytes");t=a.get("ElapsedTime");rtt=tcp.get("MinRTT")
        if modo=="upload":
            if d.get("Origin") not in (None,"server") or d.get("Test") not in (None,"upload"):return None,0,None
            # O servidor pode omitir AppInfo; BytesReceived confirma tráfego TCP,
            # mas inclui overhead. Não misturar os dois contadores.
            if type(n) is not int or n<0 or type(t) is not int or t<=0:
                n=tcp.get("BytesReceived");t=tcp.get("ElapsedTime")
        Mbps=n*8/t if type(n) is int and n>=0 and type(t) is int and t>0 else None
        return Mbps,t if Mbps is not None else 0,rtt/1000 if type(rtt) is int and rtt>0 else None
    except (ValueError,TypeError,AttributeError,OverflowError):return None,0,None

class UploadNaoConfirmado(RuntimeError):
    """Amostra local não equivale ao recebimento no servidor."""
    def __init__(self,estimativa):self.estimativa=estimativa

async def _teste(url,modo,emitir,cancelar):
    """Uma conexão NDT7, com leitura/condução concorrentes no upload.
    Resultado de download usa bytes recebidos; upload usa medidas do receptor.
    """
    from websockets.asyncio.client import connect
    from websockets.exceptions import ConnectionClosedOK
    inicio=0.;ultimo=0.;bytes_=0;taxa=None;tempo=0;latencia=None;last_data=0.;enviados=0;fim_envio=0.;recepcao_fim=False;origem=None
    async with asyncio.timeout(23):
        async with connect(url,subprotocols=[PROTOCOLO],compression=None,ping_interval=None,
                           open_timeout=8,close_timeout=2,max_size=16*2**20,max_queue=8) as ws:
            if ws.subprotocol!=PROTOCOLO:raise RuntimeError("Servidor não negociou NDT7.")
            inicio=time.monotonic()
            async def receber():
                nonlocal ultimo,bytes_,taxa,tempo,latencia,last_data,recepcao_fim,origem
                while not cancelar.is_set():
                    try:msg=await asyncio.wait_for(ws.recv(),timeout=.5)
                    except TimeoutError:
                        if time.monotonic()-inicio>13:raise RuntimeError("Tempo do teste excedido.")
                        continue
                    except ConnectionClosedOK:recepcao_fim=True;return
                    agora=time.monotonic()
                    if agora-inicio>13:raise RuntimeError("Tempo do teste excedido.")
                    if isinstance(msg,bytes):
                        if modo!="download":raise RuntimeError("Resposta inesperada.")
                        bytes_+=len(msg);last_data=agora
                    else:
                        m,t,r=medida(msg,modo)
                        if m is not None:
                            # A métrica TCP é alternativa; se AppInfo existe,
                            # mantenha a mesma base até finalizar.
                            app,_,_=medida(msg)
                            fonte="app" if app is not None else "tcp"
                            if fonte=="app" and origem!="app" or fonte==origem and t>=tempo or origem is None:
                                taxa,tempo,origem=m,t,fonte
                        if r is not None:latencia=r if latencia is None else min(latencia,r)
                    if agora-ultimo>=.15:
                        v=bytes_*8/max(.001,agora-inicio)/1e6 if modo=="download" else taxa
                        if v is not None:emitir(modo,v,latencia)
                        ultimo=agora
            async def enviar():
                nonlocal enviados,fim_envio
                bloco=os.urandom(256*1024)
                try:
                    while not cancelar.is_set() and not recepcao_fim and time.monotonic()-inicio<10:
                        await ws.send(bloco);enviados+=len(bloco);fim_envio=time.monotonic()
                        if fim_envio-ultimo>=.15 and taxa is None:
                            emitir(modo,enviados*8/max(.001,fim_envio-inicio)/1e6,latencia)
                        # Mesmo quando o buffer não bloqueia, permite processar as mensagens do receptor.
                        await asyncio.sleep(0)
                except ConnectionClosedOK:return
                # O servidor encerra a medição e envia a última amostra; não feche antes dela.
                return
            if modo=="upload":
                async with asyncio.TaskGroup() as tg:
                    tg.create_task(receber());tg.create_task(enviar())
            else:await receber()
            if cancelar.is_set():raise InterruptedError("Teste cancelado.")
            if modo=="download":
                duracao=last_data-inicio
                if not bytes_ or duracao<2:raise RuntimeError("Amostra de download insuficiente.")
                taxa=bytes_*8/duracao/1e6
            elif taxa is None or tempo<2_000_000:
                duracao=fim_envio-inicio
                raise UploadNaoConfirmado(enviados*8/duracao/1e6 if duracao>=2 and enviados else None)
            emitir(modo,taxa,latencia)
            return taxa,latencia,origem

async def latencia_inicial(url):
    """Mede conexão TCP ao servidor escolhido, sem revelar token nem confundir com ICMP."""
    inicio=time.monotonic()
    _,socket=await asyncio.wait_for(asyncio.open_connection(urlsplit(url).hostname,443),timeout=4)
    valor=(time.monotonic()-inicio)*1000
    socket.close()
    await socket.wait_closed()
    return valor

def medir(alvo,emitir,cancelar):
    """Fases independentes; resultados válidos sobrevivem à falha ou cancelamento."""
    async def ambos():
        r=dict(download=None,upload=None,ping=None,machine=alvo["machine"],erros=[],cancelado=False)
        if not cancelar.is_set():
            try:
                r["ping"]=await latencia_inicial(alvo["download"])
                emitir("ping",r["ping"],None)
            except Exception:r["erros"].append("Latência inicial indisponível.")
        for modo in ("download","upload"):
            if cancelar.is_set():break
            emitir("fase_"+modo,0,None)
            try:
                valor,_,origem=await _teste(alvo[modo],modo,emitir,cancelar)
                r[modo]=valor
                if modo=="upload":r["upload_origem"]=origem
            except InterruptedError:break
            except UploadNaoConfirmado as e:
                r["upload_estimativa"]=e.estimativa;r["erros"].append("Upload: servidor não confirmou recebimento.")
            except Exception:
                # Nunca exponha URL autenticada nem descarte fases já confirmadas.
                r["erros"].append(modo.title()+": medição não confirmada pelo teste.")
        r["cancelado"]=cancelar.is_set()
        return r
    return asyncio.run(ambos())
