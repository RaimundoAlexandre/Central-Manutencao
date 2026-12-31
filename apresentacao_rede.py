"""Adaptação pura dos registros para apresentação; não altera a detecção."""
def itens(valor):
    """Aceita listas ou registro único já retornados pela consulta."""
    return valor if isinstance(valor,list) else [valor] if isinstance(valor,dict) else []

def valor(v):
    """Não confunde zero ou False com informação indisponível."""
    if v is None or v == "":return "—"
    if isinstance(v,list):return ", ".join(str(x) for x in v) or "—"
    return str(v)

def registro(linha, detalhe, categoria=None):
    """Cria campos pesquisáveis, preservando detalhes integrais."""
    linha=tuple(map(valor,linha))
    return {"linha":linha,"detalhe":detalhe,"categoria":categoria,
            "busca":(" ".join(linha)+" "+detalhe).casefold()}

def conexoes(r):
    """Apresenta TCP e UDP sem inventar conexão remota, risco ou identidade."""
    proc={str(p.get("ProcessId")):p for p in itens(r.get("processos")) if isinstance(p,dict) and p.get("ProcessId") is not None}
    linhas=[]
    for grupo in ("tcp","udp"):
        for x in itens(r.get(grupo)):
            if not isinstance(x,dict):continue
            pid=x.get("OwningProcess")
            p=proc.get(str(pid),{})
            nome=p.get("Name") or "Não identificado"
            estado=x.get("State")
            estabelecida=grupo=="tcp" and estado=="Established"
            categoria="UDP" if grupo=="udp" else "TCP conectado" if estabelecida else "TCP em escuta" if estado=="Listen" else None
            exibido="Ponto UDP" if grupo=="udp" else "Conectado" if estabelecida else "Em escuta" if estado=="Listen" else valor(estado)
            campos=(("Aplicativo",nome),("PID",pid),("Caminho",p.get("ExecutablePath")),("Endereço local",x.get("LocalAddress")),
                    ("Porta local",x.get("LocalPort")),("Endereço remoto",x.get("RemoteAddress") if estabelecida else None),
                    ("Porta remota",x.get("RemotePort") if estabelecida else None),("Estado",exibido))
            linhas.append(registro((nome,grupo.upper(),x.get("LocalPort"),x.get("RemotePort") if estabelecida else None,x.get("RemoteAddress") if estabelecida else None,exibido),
                "\n".join(f"{k}: {valor(v)}" for k,v in campos),categoria))
    return linhas

def perfis(r):
    """Distingue configuração desconhecida de proteção habilitada."""
    origem={str(x.get("Name")).casefold():x for x in itens(r.get("perfis")) if isinstance(x,dict)}
    nomes=(("domain","Domínio"),("private","Privado"),("public","Público"))
    def politica(v):
        return {"block":"Bloquear","allow":"Permitir"}.get(str(v).casefold(), "Não informado")
    linhas=[]
    for chave,nome in nomes:
        p=origem.get(chave,{})
        estado=str(p.get("Enabled")).casefold()
        linhas.append({"nome":nome,"estado":{"true":"Ativo","false":"Desativado"}.get(estado,"Não informado"),
            "tom":{"true":"sucesso","false":"erro"}.get(estado,"info"),
            "entrada":politica(p.get("DefaultInboundAction")),"saida":politica(p.get("DefaultOutboundAction"))})
    return linhas

def regras(r):
    """Reutiliza exatamente os achados existentes; ausência de alerta não certifica segurança."""
    from protecao import achados_rede
    alertas={str(a.alvo):a for a in achados_rede(r) if a.tipo=="regra"}
    linhas=[]
    for x in itens(r.get("regras")):
        if not isinstance(x,dict):continue
        a=alertas.get(str(x.get("nome")))
        detalhe="\n".join(f"{k}: {valor(x.get(c))}" for k,c in (("Regra","titulo"),("Identificador","nome"),("Perfil","perfil"),("Protocolo","protocolo"),("Portas","porta"),("Programa","programa"),("Serviço","servico"),("Origem","remoto")))
        if a:detalhe+="\n\n"+a.detalhe
        linhas.append(registro((x.get("titulo"),x.get("perfil"),x.get("protocolo"),x.get("porta"),a.risco if a else "—"),detalhe))
    return linhas

def alteracoes(eventos):
    """Mostra data e categoria sem interpretar a autoria de eventos."""
    linhas=[]
    for e in eventos:
        data,_,mensagem=str(e).partition("\n")
        categoria="Exclusões do Defender" if "\\exclusions\\" in mensagem.casefold() else "Configuração do Defender"
        linhas.append(registro((data,categoria),str(e)))
    return linhas
