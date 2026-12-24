"""Prévia e renomeação sem substituição de arquivos, com desfazer por identidade."""
import os
import re
import stat
import uuid
from pathlib import Path

RESERVADO=re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]|CONIN\$|CONOUT\$)$",re.I)

def chave(p):
    """Windows normalmente compara nomes sem distinguir caixa."""
    return str(p).casefold()

def identidade(p):
    """Rejeita links, pontos de reanálise e arquivos modificados após a prévia."""
    s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or getattr(s,"st_file_attributes",0)&0x400:
        raise ValueError("Selecione um arquivo comum, sem links.")
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns

def validar_nome(nome):
    """Não permite nomes reservados, caracteres de controle ou caminho embutido."""
    if (not nome or nome.endswith((" ",".")) or any(c in '<>:"/\\|?*' or ord(c)<32 for c in nome)
        or RESERVADO.fullmatch(nome.split(".")[0].rstrip()) or len(nome.encode("utf-16-le"))//2>255):
        raise ValueError("Nome inválido ou reservado.")

def plano(arquivos,modo,a="",b="",inicio=1):
    """Cria prévia imutável; extensão original é preservada em todos os modos."""
    itens=[];vistos=set()
    for i,arquivo in enumerate(arquivos):
        p=Path(arquivo)
        id_=identidade(p)
        # Resolve a pasta, não segue reparse point no arquivo selecionado.
        p=p.parent.resolve()/p.name
        bases=[Path(os.environ[k]).resolve() for k in ("WINDIR","ProgramFiles","ProgramFiles(x86)") if os.environ.get(k)]
        if any(p.is_relative_to(x) for x in bases):raise ValueError("Pastas de sistema e programas não são elegíveis.")
        s=p.stem
        if modo=="Prefixo":s=a+s
        elif modo=="Sufixo":s=s+a
        elif modo=="Substituir":
            if not a:raise ValueError("Informe o texto a substituir.")
            s=s.replace(a,b)
        elif modo=="Numeração":s=(a or "Arquivo")+"_"+str(inicio+i).zfill(max(3,len(str(inicio+len(arquivos)-1))))
        elif modo=="Maiúsculas":s=s.upper()
        elif modo=="Minúsculas":s=s.lower()
        else:raise ValueError("Modo inválido.")
        if not s:raise ValueError("Nome sem conteúdo.")
        nome=s+p.suffix;validar_nome(nome);q=p.with_name(nome)
        if chave(q) in vistos:raise ValueError("Dois arquivos teriam o mesmo nome: "+q.name)
        vistos.add(chave(q))
        if q.exists() and chave(q)!=chave(p):raise ValueError("Já existe: "+q.name)
        if q.is_symlink():raise ValueError("Destino é um link.")
        if q.name!=p.name:itens.append((p,q,id_))
    return itens

def mover(p,q,id_):
    """Revalida o alvo; Windows os.rename nunca sobrescreve outro arquivo."""
    if identidade(p)!=id_:raise RuntimeError("Arquivo alterado desde a revisão: "+p.name)
    if chave(p)==chave(q):
        if p.name==q.name:return
        # Troca exclusiva de caixa passa por nome temporário para suportar NTFS.
        temp=p.with_name(".winoptimus-"+uuid.uuid4().hex+p.suffix)
        os.rename(p,temp)
        try:os.rename(temp,q)
        except Exception as e:
            try:os.rename(temp,p)
            except OSError as e2:raise RuntimeError(f"Não foi possível reverter: {temp} → {p}: {e2}") from e
            raise
    else:
        os.rename(p,q)

def aplicar(itens):
    """Aplica plano revisado, com retorno explícito de mudanças e falhas parciais."""
    for p,q,id_ in itens:
        if identidade(p)!=id_ or (chave(p)!=chave(q) and (q.exists() or q.is_symlink())):
            return [],"Arquivo ou destino mudou; refaça a prévia."
    feitos=[]
    try:
        for p,q,id_ in itens:
            mover(p,q,id_);feitos.append((q,p,id_))
    except Exception as e:
        falhas=[];pendentes=[]
        for q,p,id_ in reversed(feitos):
            try:mover(q,p,id_)
            except Exception as err:falhas.append(str(err));pendentes.append((q,p,id_))
        return list(reversed(pendentes)),str(e)+("\nReversão parcial: "+"; ".join(falhas) if falhas else "\nAlterações anteriores revertidas.")
    return list(reversed(feitos)),None
