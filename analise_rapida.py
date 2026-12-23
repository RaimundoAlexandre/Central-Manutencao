"""Análise manual, de leitura, com resultados agregados e cache independente.

Não executa SFC/DISM, reparos, limpezas, testes de escrita, atualização de
drivers nem coleta nomes de arquivos, senhas ou números de série no cache.
"""
import json
import datetime
import math
import time
from pathlib import Path

ITENS = (
    ("limpeza","Arquivos desnecessários"),
    ("inicio","Inicialização do Windows"),
    ("seguranca","Proteção do Windows"),
    ("dispositivos","Dispositivos"),
    ("discos","Saúde dos discos"),
    ("espaco","Espaço em disco"),
    ("programas","Programas desatualizados"),
)
ESTADOS = {"sucesso","aviso","erro","info","neutro"}


def _limpeza():
    from limpeza import analisar, tamanho
    arquivos,falhas=analisar()
    # Não inclui Prefetch excepcional, lixeira, cache Store ou DISM.
    texto=tamanho(sum(a.tamanho for a in arquivos))
    return ("aviso" if falhas else "info",
            texto+(" • parcial" if falhas else " • elegível"))


def _inicio():
    from consultas_windows import consultar
    dados=consultar("Inicialização")
    return "info",f"{len(dados)} entradas registradas"


def _seguranca():
    from consultas_windows import consultar
    dados=consultar("Segurança")
    if len(dados)!=1:return "neutro","Não informado"
    valores=[dados[0].get(k) for k in ("AntivirusEnabled","RealTimeProtectionEnabled")]
    if all(v is True for v in valores):return "sucesso","Defender ativo"
    if any(v is False for v in valores):return "aviso","Verificar proteção"
    return "neutro","Não informado"


def _dispositivos():
    from consultas_windows import consultar
    dados=consultar("Dispositivos")
    if not dados:return "neutro","Não informado"
    estados=[str(d.get("Status") or "").casefold() for d in dados]
    nao_ok=sum(x not in ("ok","") for x in estados)
    desconhecidos=estados.count("")
    if nao_ok:return "aviso",f"{nao_ok} com estado diferente de OK"
    if desconhecidos:return "aviso",f"{desconhecidos} sem estado informado"
    # Não deduz que drivers estão atualizados.
    return "sucesso",f"{len(estados)} com estado OK"


def _discos():
    from sistema import dados_discos
    discos=dados_discos()
    if not isinstance(discos,list) or not discos:return "neutro","Não informado"
    estados=[{"Healthy":0,"Warning":1,"Unhealthy":2}.get(d.get("HealthStatus"),d.get("HealthStatus")) for d in discos]
    if any(type(x) is int and x in (1,2) for x in estados):
        return "aviso","Windows relatou atenção ou falha"
    if all(type(x) is int and x==0 for x in estados):
        return "sucesso",f"{len(estados)} saudáveis (Windows)"
    return "neutro","Saúde não confirmada"


def volumes_locais():
    """Consulta volumes fixos do Windows; não soma pontos de montagem repetidos."""
    from consultas_windows import consultar
    dados=consultar("Otimizar discos")
    itens={}
    for d in dados:
        letra=str(d.get("DriveLetter") or "").upper()
        total,livre=d.get("Size"),d.get("SizeRemaining")
        if (len(letra)==1 and letra in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" and
            type(total) is int and type(livre) is int and 0<=livre<=total and total>0):
            itens[letra+":"]=(total,livre)
    return sorted((letra,total,livre) for letra,(total,livre) in itens.items())


def _espaco():
    itens=volumes_locais()
    if not itens:return "neutro","Não informado"
    livre=sum(x[2] for x in itens)
    return ("aviso" if any(f/t<.1 for _,t,f in itens) else "info",
            f"{len(itens)} un. • {livre/2**30:.1f} GiB livres")


def _programas():
    from sistema import package_rows
    # WinGet enumera quando upgrade não recebe pacote ou --all. A leitura é
    # limitada; saída vazia não prova que todos os programas estão atualizados.
    itens=package_rows("upgrade",timeout=20)
    if not itens:return "neutro","Nenhuma atualização confirmada"
    return "aviso",f"{len({r[1].casefold() for r in itens})} atualizações identificadas"


CONSULTAS = dict(zip((k for k,_ in ITENS),
                     (_limpeza,_inicio,_seguranca,_dispositivos,_discos,_espaco,_programas)))


def analisar(progresso=None):
    """Executa só por solicitação; cada falha é isolada e exibida como desconhecida."""
    resultados={}
    for indice,(chave,_) in enumerate(ITENS,1):
        try:
            estado,valor=CONSULTAS[chave]()
            if estado not in ESTADOS or not isinstance(valor,str):raise ValueError("Resultado inválido.")
            resultados[chave]=[estado,valor[:180]]
        except Exception:
            resultados[chave]=["neutro","Indisponível"]
        if progresso is not None:progresso(indice)
    return {"schema":1,"data":time.time(),"resultados":resultados}


def validar(dados):
    """Aceita apenas um resumo conhecido; nunca interpreta texto de cache como comando."""
    if not isinstance(dados,dict) or dados.get("schema")!=1:return None
    data=dados.get("data")
    if type(data) not in (int,float) or not math.isfinite(data) or not 0<data<253402300799:return None
    try:datetime.datetime.fromtimestamp(data)
    except (ValueError,OverflowError,OSError):return None
    linhas=dados.get("resultados")
    if not isinstance(linhas,dict) or set(linhas)!=set(CONSULTAS):return None
    for v in linhas.values():
        if not isinstance(v,list) or len(v)!=2 or not isinstance(v[0],str) or v[0] not in ESTADOS or not isinstance(v[1],str) or len(v[1])>180:return None
    return dados


def resumir(dados):
    """Índice orientativo: OK=1, atenção=0,5, falha=0; informação e N/D sem peso.

    Preserva o esquema de cache anterior. Limpeza parcial e dispositivos sem
    estado conhecido não são evidências de falha. Espaço acima do limite
    de atenção já era registrado como informativo nas versões anteriores.
    """
    dados=validar(dados)
    if dados is None:return None
    estados={}
    for chave,(estado,valor) in dados["resultados"].items():
        if chave=="limpeza" and estado=="aviso" and valor.endswith(" • parcial"):
            estado="neutro"
        if chave=="dispositivos" and estado=="aviso" and valor.endswith(" sem estado informado"):
            estado="neutro"
        if chave=="espaco" and estado=="info":
            estado="sucesso"
        estados[chave]=estado
    contagem={estado:list(estados.values()).count(estado) for estado in ESTADOS}
    avaliados=sum(contagem[k] for k in ("sucesso","aviso","erro"))
    nota=round(100*(contagem["sucesso"]+.5*contagem["aviso"])/avaliados) if avaliados else None
    return {"nota":nota,"avaliados":avaliados,"contagem":contagem,"estados":estados}


def ler_cache(path):
    """Não faz consultas ao Windows ao abrir; limita tamanho e valida a versão."""
    try:
        with Path(path).open("rb") as f:raw=f.read(32769)
        if len(raw)>32768:return None
        return validar(json.loads(raw))
    except (OSError,ValueError,TypeError,OverflowError):
        return None


def salvar_cache(path,dados):
    """Salva atomicamente apenas os agregados da análise explicitamente iniciada."""
    from PySide6.QtCore import QSaveFile,QIODevice
    if validar(dados) is None:raise ValueError("Análise inválida.")
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    f=QSaveFile(str(path));raw=json.dumps(dados,ensure_ascii=False).encode("utf8")
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():
        raise OSError("Não foi possível salvar a análise.")


def apresentar(valor,traduzir):
    """Traduz a mensagem no momento da exibição, inclusive resultados do cache."""
    import re
    padroes=(
        (r"(\d+) entradas registradas","{n} entradas registradas"),
        (r"(\d+) com estado diferente de OK","{n} com estado diferente de OK"),
        (r"(\d+) sem estado informado","{n} sem estado informado"),
        (r"(\d+) com estado OK","{n} com estado OK"),
        (r"(\d+) saudáveis \(Windows\)","{n} saudáveis (Windows)"),
        (r"(\d+) atualizações identificadas","{n} atualizações identificadas"),
    )
    for padrao,modelo in padroes:
        m=re.fullmatch(padrao,valor)
        if m:return traduzir(modelo).format(n=m.group(1))
    return traduzir(valor)
