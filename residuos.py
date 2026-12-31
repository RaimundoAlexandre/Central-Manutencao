"""Revisão de sobras baseada em desinstalações documentadas, sem adivinhar pastas."""
import os
import json
import re
import stat
import time
from pathlib import Path
from sistema import DATA, read_json, package, package_rows
from limpeza import tamanho

HIST = DATA / "desinstalados.json"


def inventario():
    rows=read_json(r"""
    $paths=@('HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKCU:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall')
    $p=@(foreach($path in $paths){
      if(Test-Path -LiteralPath $path -ErrorAction Stop){
        Get-ChildItem -LiteralPath $path -ErrorAction Stop | ForEach-Object {
          Get-ItemProperty -LiteralPath $_.PSPath -ErrorAction Stop
        } | Where-Object {$_.DisplayName -and -not $_.SystemComponent} |
          Select-Object DisplayName,InstallLocation,Publisher,PSPath
      }
    })
    ConvertTo-Json -InputObject $p -Compress
    """)
    if not isinstance(rows,list) or any(not isinstance(x,dict) or not isinstance(x.get("DisplayName"),str) or not isinstance(x.get("PSPath"),str) for x in rows):
        raise RuntimeError("Inventário de aplicativos incompleto; operação recusada.")
    return rows


def _historico():
    try:
        r = json.loads(HIST.read_text(encoding="utf8"))
        return [x for x in r if isinstance(x,dict) and isinstance(x.get("DisplayName"),str)]
    except (OSError, ValueError, TypeError):
        return []


def desinstalar(ident):
    antes=inventario()
    estado, saida=package("uninstall",ident)
    depois=inventario()
    chaves={x.get("PSPath") for x in depois}
    removidos=[x for x in antes if x.get("PSPath") and x["PSPath"] not in chaves]
    registrar_removidos(removidos)
    return estado, saida+f"\nAplicativos removidos do inventário: {len(removidos)}. Revise resíduos na próxima etapa."


def registrar_removidos(removidos):
    """Persiste somente registros de desinstalação confirmados pelo chamador."""
    if removidos:
        DATA.mkdir(exist_ok=True)
        temp=HIST.with_suffix(".tmp")
        temp.write_text(json.dumps((_historico()+removidos)[-500:],ensure_ascii=False),encoding="utf8")
        temp.replace(HIST)


def _nomes_eventos():
    try:
        return read_json(r"""
        $ErrorActionPreference='SilentlyContinue'
        $eventos=@(Get-WinEvent -FilterHashtable @{LogName='Application';ProviderName='MsiInstaller';Id=1034;StartTime=(Get-Date).AddDays(-180)} -MaxEvents 500 |
          ForEach-Object {if($_.Properties.Count -gt 4 -and $_.Properties[4].Value -eq 0){[string]$_.Properties[0].Value}})
        ConvertTo-Json -InputObject $eventos -Compress
        """)
    except Exception:
        return []


def _raizes():
    return [Path(os.environ[v]) for v in ("LOCALAPPDATA","APPDATA","ProgramData","ProgramFiles","ProgramFiles(x86)") if os.environ.get(v)]


def _normal(s):
    return re.sub(r"[^a-z0-9]", "", s.casefold())


# Elimina somente sufixos de versão explícitos, sem aproximação por marca.
def _aliases(nome):
    base=re.sub(r"(?i)\s+(?:(?:version|versão|v)\s*)?\d+(?:\.\d+)+(?:\s*\((?:x64|x86|64-bit|32-bit)\))?$","",nome).strip()
    return {_normal(nome),_normal(base)}

PROTEGIDOS={"microsoft","windows","commonfiles","packages","programs","temp","system","system32",
            "google","mozilla","adobe","nvidia","intel","amd","app","apps","data","cache",
            "desktop","documents","downloads","shared","setup","install","users","public",
            "windowsapps","modifiablewindowsapps","microsoftoffice","programdata","appdata"}

def _path_seguro(p,raizes):
    try:
        if not p.is_absolute() or p.parent not in raizes or p.name in (".",".."):
            return False
        for x in (*reversed(p.parents),p):
            i=x.lstat()
            if not stat.S_ISDIR(i.st_mode) or getattr(i,"st_file_attributes",0)&0x400:
                return False
        return True
    except OSError:
        return False


def analisar(registros_alvo=None):
    """Restringe a análise profunda a registros removidos confirmados, se fornecidos."""
    atuais=inventario()
    instalados={n for x in atuais for n in _aliases(x.get("DisplayName") or "") if n}
    locais=[Path(os.path.expandvars(str(x.get("InstallLocation") or ""))) for x in atuais if x.get("InstallLocation")]
    registros=registros_alvo if registros_alvo is not None else _historico()+[{"DisplayName":n} for n in _nomes_eventos() if isinstance(n,str)]
    raizes=_raizes(); encontrados={}
    indice={}
    for raiz in raizes:
        try:
            for p in raiz.iterdir():
                indice.setdefault((raiz,_normal(p.name)),[]).append(p)
        except OSError:
            continue
    for r in registros:
        nome=r["DisplayName"]
        aliases={n for n in _aliases(nome) if len(n)>=4 and n not in PROTEGIDOS}
        # Se qualquer variante coincidir com software ativo, conserva todas as pastas.
        if not aliases or any(n in x or x in n for n in aliases for x in instalados):
            continue
        for raiz in raizes:
            pastas=[p for n in aliases for p in indice.get((raiz,n),[])]
            local=r.get("InstallLocation")
            if local:
                p=Path(os.path.expandvars(str(local).strip().strip('"')))
                norm=_normal(p.name)
                # Caminho histórico explícito: admite diferença de versão no nome,
                # mas exige correspondência distintiva e mantém limite de pasta direta.
                if p.parent==raiz and norm not in PROTEGIDOS and len(norm)>=6 and any(
                    min(len(n),len(norm))>=6 and (norm in n or n in norm) for n in aliases):
                    pastas.append(p)
            for p in pastas:
                norm=_normal(p.name)
                if norm in PROTEGIDOS or any(norm in x or x in norm for x in instalados):
                    continue
                if not _path_seguro(p,raizes) or any(p==x or p in x.parents or x in p.parents for x in locais):
                    continue
                encontrados[str(p)]=(nome,p)
    return list(encontrados.values()),len(registros)


def _medir(p,deadline):
    """Tamanho lógico conhecido; não segue links e limita custo de análise."""
    total=0;partial=False;stack=[p];count=0
    while stack:
        if time.monotonic()>=deadline:return total,True
        try:
            with os.scandir(stack.pop()) as it:
                for entry in it:
                    count+=1
                    if count>50000 or time.monotonic()>=deadline:return total,True
                    try:
                        info=entry.stat(follow_symlinks=False)
                        if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:
                            partial=True;continue
                        if stat.S_ISDIR(info.st_mode):stack.append(entry.path)
                        elif stat.S_ISREG(info.st_mode):total+=info.st_size
                    except OSError:partial=True
        except OSError:partial=True
    return total,partial

def analisar_detalhado(registros_alvo=None):
    """Mede somente candidatos do escopo indicado."""
    itens,evidencias=analisar() if registros_alvo is None else analisar(registros_alvo)
    limite=time.monotonic()+12
    tamanhos={}
    for _,p in itens:
        if time.monotonic()>=limite:break
        if _path_seguro(p,_raizes()):tamanhos[str(p)]=_medir(p,min(limite,time.monotonic()+2))
    return itens,evidencias,tamanhos

def identidade_pasta(p):
    if not _path_seguro(p,_raizes()):return None
    try:
        st=p.lstat()
        return (st.st_dev,st.st_ino,st.st_mtime_ns) if st.st_ino else None
    except OSError:return None


def remover(itens,identidades,registros_alvo=None):
    """Revalida elegibilidade e identidade antes de enviar à Lixeira."""
    from send2trash import send2trash
    atuais,_=analisar() if registros_alvo is None else analisar(registros_alvo)
    permitidos={str(p) for _,p in atuais}
    removidos=0
    for _,p in itens:
        if str(p) not in permitidos: continue
        ident=identidades.get(str(p))
        if ident is None or identidade_pasta(p)!=ident:continue
        try:
            send2trash(str(p))
            removidos+=1
        except OSError:
            pass
    return "Concluído" if removidos==len(itens) else "Parcial",f"Pastas enviadas à Lixeira: {removidos}. Ignoradas: {len(itens)-removidos}."

from PySide6.QtCore import Qt,QSize
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QFileIconProvider)
from visual import texto
from idioma import tr
from componentes import painel,box,RotuloElidido,colunas_legiveis

class PreviaResiduos(QDialog):
    """Prévia compacta; mantém a seleção e a confirmação independentes."""
    def __init__(self,parent,itens,evidencias,tamanhos=None,integrado=False):
        super().__init__(parent)
        self.itens=itens
        self.identidades={str(p):identidade_pasta(p) for _,p in itens}
        self.tamanhos=tamanhos or {}
        self.setWindowTitle(tr("Revisar resíduos de aplicativos"))
        self.resize(920 if itens else 580,490 if itens else 290)
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        if not integrado:painel(layout,"Revisar resíduos de aplicativos","Possíveis sobras identificadas por registros de desinstalação.","clean")
        else:layout.setContentsMargins(4,8,4,4)
        row=QHBoxLayout();layout.addLayout(row)
        for title,value in (("Registros consultados",evidencias),("Possíveis resíduos",len(itens)),("Tamanho estimado",self.resumo(itens))):
            v=box(row,weight=1);v.setContentsMargins(12,8,12,8);v.setSpacing(2)
            v.addWidget(texto(str(value),"metric"));v.addWidget(texto(title,"sub"))
        self.table=None
        if itens:
            aviso=texto("Revise o conteúdo e o caminho antes de marcar. As pastas selecionadas serão enviadas à Lixeira, se ainda forem elegíveis.","sub")
            aviso.setWordWrap(True);layout.addWidget(aviso)
            self.table=QTableWidget(len(itens),3);self.table.setHorizontalHeaderLabels(["Aplicativo","Tamanho","Pasta"])
            self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Interactive);self.table.setColumnWidth(0,220)
            self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
            self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.verticalHeader().hide()
            self.table.verticalHeader().setDefaultSectionSize(40);self.table.setIconSize(QSize(26,26))
            self.table.setAlternatingRowColors(True);self.table.setShowGrid(False)
            self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection)
            self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            icon=QFileIconProvider().icon(QFileIconProvider.IconType.Folder)
            for i,(name,path) in enumerate(itens):
                item=QTableWidgetItem(icon,name)
                if self.identidades.get(str(path)) is not None:
                    item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Unchecked)
                else:
                    item.setFlags(item.flags()&~Qt.ItemIsUserCheckable)
                    item.setText(name+" • bloqueada")
                    item.setToolTip("Pasta indisponível ou identidade não confirmada; não será removida.")
                self.table.setItem(i,0,item)
                self.table.setItem(i,1,QTableWidgetItem(self.resumo([(name,path)])))
                p=QTableWidgetItem(str(path));p.setToolTip(str(path));self.table.setItem(i,2,p)
            colunas_legiveis(self.table,2,{0:220,1:110})
            layout.addWidget(self.table,1)
            self.caminho=RotuloElidido("Selecione uma linha para ver o caminho completo.","sub")
            layout.addWidget(self.caminho);self.table.itemSelectionChanged.connect(self.mostrar_caminho)
            indisponiveis=sum(v is None for v in self.identidades.values())
            if indisponiveis:layout.addWidget(texto(f"{indisponiveis} pasta(s) sem identidade confirmada; bloqueadas para remoção.","warning"))
        else:
            layout.addWidget(texto("Não há registros de desinstalação disponíveis para analisar." if not evidencias else "Nenhum resíduo elegível identificado.", "sub" if not evidencias else "success"))
            nota=texto("A análise usa registros de desinstalação disponíveis; não identifica todas as pastas antigas.","sub");nota.setWordWrap(True);layout.addWidget(nota)
        if self.table or not integrado:
            row=QHBoxLayout()
            if self.table:
                self.selection_label=texto("0 selecionado(s)","sub");row.addWidget(self.selection_label,1)
                self.review=QPushButton(tr("Revisar selecionados"));self.review.setObjectName("blue")
                self.review.setEnabled(False);self.review.clicked.connect(self.accept);row.addWidget(self.review)
                self.table.itemChanged.connect(self.atualizar_selecao)
            else:row.addStretch()
            if not integrado:
                close=QPushButton(tr("Fechar"));close.clicked.connect(self.reject);row.addWidget(close)
            layout.addLayout(row)
        if not self.table:layout.addStretch()
    def mostrar_caminho(self):
        """Mostra o alvo integral no tooltip mesmo se o caminho for longo."""
        i=self.table.currentRow()
        self.caminho.setText(str(self.itens[i][1]) if i>=0 else "Selecione uma linha.")

    def resumo(self,itens):
        if not itens:return tamanho(0)
        known=[self.tamanhos.get(str(p)) for _,p in itens]
        if not any(x is not None for x in known):return "Não calculado"
        total=sum(x[0] for x in known if x is not None)
        return ("≥ " if any(x is None or x[1] for x in known) else "")+tamanho(total)
    def atualizar_selecao(self,*_):
        selected=self.selecionados();self.review.setEnabled(bool(selected))
        self.selection_label.setText(f"{len(selected)} selecionado(s) • {self.resumo(selected)}")
    def selecionados(self):
        if self.table is None:return []
        return [self.itens[i] for i in range(len(self.itens)) if self.identidades.get(str(self.itens[i][1])) is not None and self.table.item(i,0).checkState()==Qt.Checked]
