"""Descoberta ARP IPv4 restrita à interface local escolhida, sem serviços externos."""
import ctypes as C
import ipaddress as IP
import socket
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

def interfaces():
    """Obtém interfaces físicas e IPv4 utilizáveis; não escolhe VPN automaticamente."""
    from sistema import read_json
    dados=read_json(r"""
    $a=@(Get-NetIPConfiguration | Where-Object {$_.NetAdapter.Status -eq 'Up' -and $_.NetAdapter.HardwareInterface})
    $r=@(foreach($i in $a){foreach($ip in @($i.IPv4Address)){
      if($ip.IPAddress -and $ip.PrefixLength -ne $null){
        [pscustomobject]@{nome=[string]$i.InterfaceAlias;indice=[int]$i.InterfaceIndex;ip=[string]$ip.IPAddress;prefixo=[int]$ip.PrefixLength;mac=[string]$i.NetAdapter.MacAddress;gateway=[string](@($i.IPv4DefaultGateway.NextHop)[0])}
      }
    }})
    ConvertTo-Json -InputObject $r -Compress
    """)
    if not isinstance(dados,list):raise ValueError("Inventário inválido.")
    return [d for d in dados if isinstance(d,dict) and d.get("ip") and d.get("prefixo") is not None]

def alvos(d):
    """Limita redes maiores à faixa /24 em torno do próprio IPv4 (sem rotas externas)."""
    ip=IP.IPv4Address(d["ip"]);rede=IP.IPv4Network(f"{ip}/{d['prefixo']}",strict=False)
    if ip.is_loopback or ip.is_multicast or ip.is_unspecified or rede.prefixlen==0:
        raise ValueError("Interface sem faixa IPv4 local elegível.")
    faixa=IP.IPv4Network(f"{ip}/24",strict=False) if rede.prefixlen<24 else rede
    return str(faixa),[str(a) for a in faixa.hosts() if a!=ip and a in rede and a!=rede.network_address and a!=rede.broadcast_address]

def arp(ip,origem):
    """SendARP só consulta o vizinho IPv4; falha não prova que um dispositivo está desligado."""
    fn=C.WinDLL("iphlpapi").SendARP
    fn.argtypes=[C.c_uint32,C.c_uint32,C.c_void_p,C.POINTER(C.c_ulong)]
    fn.restype=C.c_ulong
    def dword(x):return int.from_bytes(socket.inet_aton(x),"little")
    buf=(C.c_ubyte*8)();n=C.c_ulong(8)
    if fn(dword(ip),dword(origem),buf,C.byref(n)) or n.value!=6:return None
    mac=bytes(buf[:6])
    if mac in (b"\x00"*6,b"\xff"*6):return None
    return ":".join(f"{b:02X}" for b in mac)

def descobrir(d,cancelar,progresso,sonda=arp):
    """Executa até 16 sondas simultâneas; libera só resultados confirmados."""
    faixa,lista=alvos(d);origem=d["ip"]
    rows=[(origem,d.get("mac") or "Não informado","Este computador",socket.gethostname())]
    iterator=iter(lista);feitos=0
    with ThreadPoolExecutor(max_workers=16) as pool:
        pend={}
        def preencher():
            while len(pend)<16 and not cancelar.is_set():
                try:ip=next(iterator)
                except StopIteration:break
                pend[pool.submit(sonda,ip,origem)]=ip
        preencher()
        while pend:
            concluidos,_=wait(pend,timeout=.2,return_when=FIRST_COMPLETED)
            for f in concluidos:
                ip=pend.pop(f);mac=f.result();feitos+=1
                if mac:rows.append((ip,mac,"Gateway" if ip==d.get("gateway") else "Dispositivo","Não identificado"))
                progresso(feitos,len(lista),len(rows))
            preencher()
    return faixa,sorted(rows,key=lambda r:IP.IPv4Address(r[0]))
