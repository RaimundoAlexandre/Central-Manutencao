"""Revisão de sobras baseada em desinstalações documentadas, sem adivinhar pastas."""
import os
import json
import re
import stat
from pathlib import Path
from sistema import DATA, read_json, package, package_rows
from limpeza import tamanho

HIST = DATA / "desinstalados.json"


def inventario():
    return read_json(r"""
    $paths=@('HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
             'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
             'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*')
    $p=@(Get-ItemProperty $paths -ErrorAction SilentlyContinue | Where-Object {$_.DisplayName -and -not $_.SystemComponent} |
      Select-Object DisplayName,InstallLocation,Publisher,PSPath)
    ConvertTo-Json -InputObject $p -Compress
    """)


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
    if removidos:
        DATA.mkdir(exist_ok=True)
        temp=HIST.with_suffix(".tmp")
        temp.write_text(json.dumps((_historico()+removidos)[-500:],ensure_ascii=False),encoding="utf8")
        temp.replace(HIST)
    return estado, saida+f"\nAplicativos removidos do inventário: {len(removidos)}. Revise resíduos na próxima etapa."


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


def analisar():
    atuais=inventario()
    instalados={_normal(x.get("DisplayName") or "") for x in atuais}
    locais=[Path(os.path.expandvars(str(x.get("InstallLocation") or ""))) for x in atuais if x.get("InstallLocation")]
    registros=_historico()+[{"DisplayName":n} for n in _nomes_eventos() if isinstance(n,str)]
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
        n=_normal(nome)
        if n in {"microsoft","windows","commonfiles","packages","programs","temp","system","system32","google","mozilla","adobe","nvidia","intel","amd"} or len(n)<4 or n in instalados or any(n in x or x in n for x in instalados if x):
            continue
        # Só pastas diretas com nome exato (normalizado) ou caminho documentado.
        for raiz in raizes:
            pastas=list(indice.get((raiz,n),[]))
            local=r.get("InstallLocation")
            if local:
                p=Path(os.path.expandvars(str(local)))
                if p.parent==raiz and _normal(p.name)==n:
                    pastas.append(p)
            for p in pastas:
                if not _path_seguro(p,raizes) or any(p==x or p in x.parents or x in p.parents for x in locais):
                    continue
                encontrados[str(p)]=(nome,p)
    return list(encontrados.values()),len(registros)


def remover(itens):
    from send2trash import send2trash
    atuais,_=analisar()
    permitidos={str(p) for _,p in atuais}
    removidos=0
    for _,p in itens:
        if str(p) not in permitidos: continue
        try:
            send2trash(str(p))
            removidos+=1
        except OSError:
            pass
    return "Concluído" if removidos==len(itens) else "Parcial",f"Pastas enviadas à Lixeira: {removidos}. Ignoradas: {len(itens)-removidos}."

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFrame,QPushButton,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView)
from visual import texto
from idioma import tr

class PreviaResiduos(QDialog):
    """Prévia compacta; mantém a seleção e a confirmação independentes."""
    def __init__(self,parent,itens,evidencias):
        super().__init__(parent)
        self.itens=itens
        self.setWindowTitle(tr("Revisar resíduos de aplicativos"))
        self.resize(650 if itens else 460,440 if itens else 230)
        layout=QVBoxLayout(self);layout.addWidget(texto("Revisar resíduos de aplicativos","heading"))
        row=QHBoxLayout();layout.addLayout(row)
        for title,value in (("Registros consultados",evidencias),("Possíveis resíduos",len(itens))):
            card=QFrame();card.setObjectName("card");v=QVBoxLayout(card)
            v.addWidget(texto(title,"sub"));v.addWidget(texto(str(value),"metric"));row.addWidget(card,1)
        self.table=None
        if itens:
            layout.addWidget(texto("Revise o conteúdo das pastas antes de selecionar. Nenhum arquivo será excluído automaticamente.","sub"))
            self.table=QTableWidget(len(itens),2);self.table.setHorizontalHeaderLabels(["Aplicativo","Pasta"])
            self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
            self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.verticalHeader().hide()
            for i,(name,path) in enumerate(itens):
                item=QTableWidgetItem(name);item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Unchecked)
                self.table.setItem(i,0,item);p=QTableWidgetItem(str(path));p.setToolTip(str(path));self.table.setItem(i,1,p)
            layout.addWidget(self.table,1)
        else:
            layout.addWidget(texto("Nenhum resíduo pôde ser identificado com segurança.","success"))
            layout.addWidget(texto("A análise usa registros de desinstalação disponíveis; não identifica todas as pastas antigas.","sub"))
        row=QHBoxLayout();row.addStretch()
        if self.table:
            self.review=QPushButton(tr("Revisar selecionados"));self.review.setObjectName("blue")
            self.review.setEnabled(False);self.review.clicked.connect(self.accept);row.addWidget(self.review)
            self.table.itemChanged.connect(lambda _:self.review.setEnabled(bool(self.selecionados())))
        close=QPushButton(tr("Fechar"));close.clicked.connect(self.reject);row.addWidget(close);layout.addLayout(row)
    def selecionados(self):
        if self.table is None:return []
        return [self.itens[i] for i in range(len(self.itens)) if self.table.item(i,0).checkState()==Qt.Checked]
