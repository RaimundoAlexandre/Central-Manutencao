"""Configuração integrada de energia pela interface oficial powercfg."""
import re
from sistema import SYS, run, plans, activate, GUID

AJUSTES = (
    ("Tela", "SUB_VIDEO", "VIDEOIDLE"),
    ("Suspensão", "SUB_SLEEP", "STANDBYIDLE"),
)

def consultar():
    """Lê índices AC/DC via API nativa, sem interpretar texto localizado."""
    import ctypes as c
    from ctypes import wintypes as w
    from uuid import UUID
    exe=SYS/"powercfg.exe"
    linhas=plans(run([exe,"/list"],timeout=20))
    if not linhas:raise RuntimeError("Nenhum plano de energia encontrado.")
    aliases={alias.upper():guid for guid,alias in re.findall(r"("+GUID+r")\s+(\w+)",run([exe,"/aliases"],timeout=20))}
    api=c.WinDLL("powrprof",use_last_error=True)
    def valor(guid,sub,setting,fonte):
        try:ids=[c.create_string_buffer(UUID(x).bytes_le,16) for x in (guid,aliases[sub],aliases[setting])]
        except (KeyError,ValueError):return None
        fn=api.PowerReadACValueIndex if fonte=="ac" else api.PowerReadDCValueIndex
        fn.argtypes=[c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p,c.POINTER(w.DWORD)]
        fn.restype=w.DWORD;out=w.DWORD()
        return out.value if fn(None,*ids,c.byref(out))==0 else None
    return {guid:(nome,bool(ativo),[valor(guid,sub,setting,fonte)
            for _,sub,setting in AJUSTES for fonte in ("ac","dc")]) for guid,nome,ativo in linhas}

def aplicar(guid,alteracoes,ativar):
    """Altera apenas ajustes explícitos; não restaura ou apaga planos."""
    if not re.fullmatch(GUID,guid):raise ValueError("Plano inválido.")
    exe=SYS/"powercfg.exe"
    if guid.casefold() not in {g.casefold() for g,_,_ in plans(run([exe,"/list"],timeout=20))}:
        raise RuntimeError("Plano não encontrado.")
    if any(type(i) is not int or not 0<=i<4 or type(v) is not int or not 0<=v<=86400 for i,v in alteracoes.items()):
        raise ValueError("Tempo inválido.")
    aplicados=[]
    try:
        for i,seg in alteracoes.items():
            titulo,sub,setting=AJUSTES[i//2]
            fonte="ac" if i%2==0 else "dc"
            run([exe,"/set"+fonte+"valueindex",guid,sub,setting,str(seg)],timeout=20)
            aplicados.append(f"{titulo} ({fonte.upper()}): {seg//60} min")
        ativo=guid.casefold() in run([exe,"/getactivescheme"],timeout=20).casefold()
        if ativar or (ativo and alteracoes):activate(guid,"Plano de energia")
    except Exception as e:
        if aplicados:return "Parcial","\n".join(aplicados)+"\nFalha: "+str(e)
        raise
    return "Executado","\n".join(aplicados) or "Plano aplicado."

def escolher(parent,dados):
    """Exibe ajustes atuais e permite selecionar alterações sem texto livre."""
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QCheckBox,QGridLayout
    from componentes import label,button,box
    dlg=QDialog(parent);dlg.setWindowTitle("Energia");dlg.resize(700,430)
    l=QVBoxLayout(dlg);l.addWidget(label("Planos de energia • Tela e suspensão","heading"))
    card=box(l);combo=QComboBox()
    for guid,(nome,ativo,_) in dados.items():combo.addItem(nome+(" • Ativo" if ativo else ""),guid)
    combo.setCurrentIndex(next((i for i,g in enumerate(dados) if dados[g][1]),0));card.addWidget(combo)
    grid=QGridLayout();card.addLayout(grid)
    grid.addWidget(label("Na tomada","section"),0,1);grid.addWidget(label("Na bateria","section"),0,2)
    campos=[]
    for i in range(4):
        if i%2==0:grid.addWidget(label(AJUSTES[i//2][0]),i//2+1,0)
        c=QComboBox();grid.addWidget(c,i//2+1,i%2+1);campos.append(c)
    ativar=QCheckBox("Ativar o plano selecionado");card.addWidget(ativar)
    def carregar(*_):
        """Valor inicial preservado; opções de alteração são explícitas."""
        for c,seg in zip(campos,dados[combo.currentData()][2]):
            c.clear();c.addItem("Manter ("+("indisponível" if seg is None else "Nunca" if seg==0 else f"{seg/60:g} min")+")",None)
            c.setEnabled(seg is not None)
            for min_ in (1,2,5,10,15,20,30,45,60,90,120,180,0):c.addItem("Nunca" if min_==0 else f"{min_} minutos",min_*60)
        ativar.setChecked(False)
    combo.currentIndexChanged.connect(carregar);carregar()
    row=QHBoxLayout();l.addLayout(row);row.addStretch()
    row.addWidget(button("Cancelar",dlg.reject));row.addWidget(button("Revisar alterações",dlg.accept,style="blue"))
    ok=dlg.exec();guid=combo.currentData();alteracoes={i:c.currentData() for i,c in enumerate(campos) if c.currentData() is not None};ativ=ativar.isChecked()
    dlg.deleteLater()
    return (guid,alteracoes,ativ) if ok and (alteracoes or ativ) else None
