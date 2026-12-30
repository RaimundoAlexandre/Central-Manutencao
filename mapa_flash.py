"""Mapa de regiões por posição, baseado em gui_map.rs do FlashTester (MIT).
Amostras confirmam somente seus pontos; lacunas nunca são pintadas como válidas.
Teste completo: offsets no fluxo de arquivos, não setores físicos.
"""
CELULAS=160
PENDENTE,GRAVADO,VALIDADO,FALHA=range(4)

def amostras(span, eventos):
    if type(span) is not int or span<=0:return ()
    pontos={}
    for inicio,fim,estado in eventos:
        if type(inicio) is not int or type(fim) is not int or not 0<=inicio<fim<=span or estado not in (GRAVADO,VALIDADO,FALHA):continue
        anterior=pontos.get(inicio)
        pontos[inicio]=FALHA if anterior==FALHA else estado
    grupos=[[] for _ in range(CELULAS)]
    for pos,estado in pontos.items():
        grupos[min(CELULAS-1,pos*CELULAS//span)].append(estado)
    return tuple(FALHA if FALHA in g else GRAVADO if GRAVADO in g else VALIDADO if g else PENDENTE for g in grupos)

def fluxo(span,gravado,relido,erros=(),incompleto=False):
    if type(span) is not int or span<=0:return ()
    gravado=max(0,min(span,gravado));relido=max(0,min(gravado,relido))
    cells=[]
    for i in range(CELULAS):
        a=span*i//CELULAS;b=span*(i+1)//CELULAS
        if any(x<b and y>a for x,y in erros):cor=FALHA
        elif b>a and b<=relido and not incompleto:cor=VALIDADO
        elif a<gravado and b>a:cor=GRAVADO
        else:cor=PENDENTE
        cells.append(cor)
    return tuple(cells)

def vivo(alvo,rapido,msg):
    marks=msg.get("marks",[])
    marks=[m for m in marks if isinstance(m,(list,tuple)) and len(m)==3 and type(m[0]) is int and type(m[1]) is int and 0<=m[0]<m[1] and isinstance(m[2],str)]
    if rapido:
        estados={"probe-written":GRAVADO,"probe-verified":VALIDADO,"probe-error":FALHA}
        return amostras(alvo["DiskSize"],[(a,b,estados[k]) for a,b,k in marks if k in estados])
    fase=msg.get("phase");total=msg.get("total",0);done=msg.get("done",0);base=msg.get("base",0)
    if type(total) is not int or type(done) is not int or type(base) is not int or not 0<=done<=total or not 0<=base or base+total>alvo["Size"]:return ()
    if fase=="Writing":return fluxo(total,done,0,[(a,b) for a,b,k in marks])
    if fase=="Verifying":return fluxo(base+total,base+total,base+done,[(a,b) for a,b,k in marks],len(marks)>=10000)
    return ()

def final(alvo,rapido,rep):
    if rapido:
        p=rep.get("probe") or {};pos=p.get("positions",[]);chars=p.get("status","");blk=p.get("block",0)
        if not isinstance(pos,list) or not isinstance(chars,str) or len(pos)!=len(chars) or type(blk) is not int or not 0<blk<=65536:return ()
        estados={"w":GRAVADO,"o":VALIDADO,"a":FALHA,"s":FALHA,"x":FALHA,"e":FALHA}
        return amostras(alvo["DiskSize"],[(i,i+blk,estados[c]) for i,c in zip(pos,chars) if type(i) is int and c in estados])
    w=(rep.get("write") or [{}])[-1];v=(rep.get("verify") or [{}])[-1]
    written=w.get("end",0);tally=v.get("tally",{});read=(v.get("stats") or {}).get("bytes",0)
    if type(written) is not int or type(read) is not int or not 0<=read<=written<=alvo["Size"]:return ()
    if not written:return ()
    errors=[(x["start"],x["end"]) for x in tally.get("bad_ranges",[]) if isinstance(x,dict) and type(x.get("start")) is int and type(x.get("end")) is int and 0<=x["start"]<x["end"]<=written]
    # Cancellation keeps the original planned extent, not a false full blue map.
    span=written if rep.get("verdict",{}).get("status")=="ok" else max(written,alvo.get("SizeRemaining",written))
    return fluxo(span,written,read,errors,bool(tally.get("bad_ranges_truncated")))
