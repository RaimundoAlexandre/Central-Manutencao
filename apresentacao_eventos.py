"""Rótulos de histórico sem inferir causa, saúde atual ou resultado de reparação."""
from collections import Counter

# IDs são específicos à origem; nunca classificar um ID isolado.
TIPOS = {
    ("microsoft-windows-windowsupdateclient",19):("Sucesso","Atualização instalada"),
    ("microsoft-windows-windowsupdateclient",20):("Falha","Falha na instalação de atualização"),
    ("microsoft-windows-kernel-power",41):("Crítico","Desligamento inesperado"),
    ("service control manager",7031):("Falha","Serviço encerrado inesperadamente"),
    ("service control manager",7034):("Falha","Serviço encerrado inesperadamente"),
    ("ntfs",55):("Falha","Corrupção do sistema de arquivos registrada"),
    ("microsoft-windows-ntfs",55):("Falha","Corrupção do sistema de arquivos registrada"),
    ("application error",1000):("Falha","Falha de aplicativo"),
    ("application hang",1002):("Falha","Aplicativo deixou de responder"),
}

def tipo_registro(d):
    """Normaliza provedor e ID dos dois painéis; desconhecido não significa falha."""
    origem=str(d.get("ProviderName") or d.get("SourceName") or "").casefold()
    ident=d.get("Id",d.get("EventIdentifier"))
    return TIPOS.get((origem,ident)) if isinstance(ident,int) else None

def chave_recorrencia(d):
    """Agrupa apenas falhas reconhecidas com mesma origem, ID e produto identificado."""
    tipo=tipo_registro(d)
    produto=d.get("ServiceTarget") or d.get("ProductName")
    mensagem=d.get("Message")
    if tipo and tipo[0] in ("Falha","Crítico") and isinstance(produto,str) and produto.strip() and isinstance(mensagem,str) and mensagem.strip():
        return (str(d.get("ProviderName") or d.get("SourceName")).casefold(),d.get("Id",d.get("EventIdentifier")),produto.casefold(),mensagem)
    return None

def resumos_registros(dados):
    """Gera uma linha legível por registro, sem modificar dados brutos nem agrupar linhas."""
    contagem=Counter(k for d in dados if (k:=chave_recorrencia(d)) is not None)
    saida=[]
    for d in dados:
        tipo=tipo_registro(d)
        produto=str(d.get("ServiceTarget") or d.get("ProductName") or "").strip()
        mensagem=" ".join(str(d.get("Message") or "").split())
        if tipo:
            texto=f"{tipo[0]} — {tipo[1]}"
            if produto:texto+=" · "+produto
        else:
            texto=(produto+" · " if produto else "")+(mensagem or "Registro sem descrição disponível")
        n=contagem.get(chave_recorrencia(d),0)
        if n>1:texto+=f" · {n} registros semelhantes"
        saida.append(texto)
    return saida
