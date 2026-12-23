"""Limpeza seletiva do perfil. Não percorre subpastas nem aceita caminhos da interface."""
import ctypes
import os
import stat
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QTreeWidget, QTreeWidgetItem, QHeaderView, QCheckBox, QGridLayout)

# Apenas nomes e extensões conhecidos, em diretórios fixos sob LocalAppData.
REGRAS = {
    "Temporários": ("Temp", "", (".tmp", ".temp", ".log", ".bak", ".dmp"), 1),
    "Cache de miniaturas": ("Microsoft/Windows/Explorer", "thumbcache_", (".db",), 1),
    "Cache de ícones": ("Microsoft/Windows/Explorer", "iconcache_", (".db",), 1),
    "Relatórios de falhas": ("CrashDumps", "", (".dmp",), 1),
    "Cache de shaders": ("D3DSCache", "", (".bin", ".cache", ".tmp"), 1),
    "Relatórios temporários": ("Microsoft/Windows/WER/Temp", "", (".tmp", ".wer", ".xml", ".dmp"), 1),
    "Temporários do Windows": ("Temp", "", (".tmp", ".temp", ".log"), 2),
    "Prefetch (excepcional)": ("Prefetch", "", (".pf",), 30),
}


def perfil():
    if os.name != "nt":
        raise OSError("Requer Windows.")
    pasta = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 28, None, 0, pasta) != 0:
        raise OSError("Perfil local indisponível.")
    raiz = Path(pasta.value)
    if not raiz.is_absolute() or raiz.drive.startswith("\\\\") or raiz == Path(raiz.anchor):
        raise OSError("Perfil não local.")
    return raiz


def pasta_segura(raiz, grupo):
    if grupo in ("Temporários do Windows", "Prefetch (excepcional)"):
        from sistema import SYS
        raiz = SYS.parent
    pasta = raiz / REGRAS[grupo][0]
    for parte in (*reversed(pasta.parents), pasta):
        info = parte.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise OSError("Diretório redirecionado.")
    return pasta


@dataclass(frozen=True)
class Arquivo:
    grupo: str
    caminho: Path
    tamanho: int
    modificado: int
    identidade: int
    dispositivo: int


def candidato(grupo, caminho, agora):
    _, prefixo, extensoes, dias = REGRAS[grupo]
    nome = caminho.name.casefold()
    if not nome.startswith(prefixo) or not nome.endswith(extensoes):
        return None
    info = caminho.lstat()
    # Excluir da seleção links, arquivos de sistema, somente leitura e offline.
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not info.st_ino
            or not info.st_size or getattr(info, "st_file_attributes", 0) & 0x1405
            or info.st_mtime > agora - dias * 86400):
        return None
    return Arquivo(grupo, caminho, info.st_size, info.st_mtime_ns, info.st_ino, info.st_dev)


def analisar(grupos=None,progresso=None):
    """Analisa categorias permitidas; Prefetch exige seleção explícita."""
    grupos = tuple(g for g in REGRAS if not g.startswith("Prefetch")) if grupos is None else tuple(grupos)
    if any(g not in REGRAS for g in grupos):raise ValueError("Categoria inválida.")
    raiz = perfil()
    agora = time.time()
    arquivos, falhas = [], 0
    pastas={}
    for grupo in dict.fromkeys(grupos):
        try:pastas.setdefault(pasta_segura(raiz,grupo),[]).append(grupo)
        except FileNotFoundError:continue
        except OSError:falhas+=1
    for pasta,categorias in pastas.items():
        if progresso:progresso(0,0,"Localizando: "+", ".join(categorias))
        try:
            with os.scandir(pasta) as entradas:
                for entrada in entradas:
                    try:
                        for grupo in categorias:
                            item=candidato(grupo,Path(entrada.path),agora)
                            if item:arquivos.append(item);break
                    except OSError:falhas+=1
        except FileNotFoundError:continue
        except OSError:falhas+=1
    return sorted(arquivos, key=lambda a: -a.tamanho), falhas


def remover_windows(item, diagnostico=None):
    """Usa o mesmo handle exclusivo para conferir a identidade e marcar a exclusão."""
    from ctypes import wintypes as w

    def recusar(motivo):
        if diagnostico is not None:
            diagnostico.append(motivo)
        return False

    class Info(ctypes.Structure):
        _fields_ = [("atributos", w.DWORD), ("criacao", w.FILETIME),
                    ("acesso", w.FILETIME), ("alteracao", w.FILETIME),
                    ("volume", w.DWORD), ("alto", w.DWORD), ("baixo", w.DWORD),
                    ("links", w.DWORD), ("id_alto", w.DWORD), ("id_baixo", w.DWORD)]

    class FileIdInfo(ctypes.Structure):
        _fields_ = [("volume", ctypes.c_uint64), ("identidade", ctypes.c_ubyte * 16)]

    api = ctypes.WinDLL("kernel32", use_last_error=True)
    abrir = api.CreateFileW
    abrir.restype = w.HANDLE
    abrir.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    api.GetFileInformationByHandle.argtypes = [w.HANDLE, ctypes.POINTER(Info)]
    api.GetFileInformationByHandleEx.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    api.GetLongPathNameW.argtypes = [w.LPCWSTR, w.LPWSTR, w.DWORD]
    api.GetLongPathNameW.restype = w.DWORD
    api.GetFinalPathNameByHandleW.argtypes = [w.HANDLE, w.LPWSTR, w.DWORD, w.DWORD]
    api.SetFileInformationByHandle.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    api.CloseHandle.argtypes = [w.HANDLE]
    # O TEMP pode usar nomes curtos 8.3 (ex.: RUNNER~1).
    # Expanda somente a grafia do caminho, sem resolver junções.
    esperado = ctypes.create_unicode_buffer(32768)
    n = api.GetLongPathNameW(str(item.caminho), esperado, len(esperado))
    if not 0 < n < len(esperado):
        return recusar(f"GetLongPathNameW: {ctypes.get_last_error()}")
    # DELETE | FILE_READ_ATTRIBUTES, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT
    h = abrir(str(item.caminho), 0x10080, 0, None, 3, 0x200000, None)
    if h == w.HANDLE(-1).value:
        return recusar(f"CreateFileW: {ctypes.get_last_error()}")
    try:
        info = Info()
        destino = ctypes.create_unicode_buffer(32768)
        n = api.GetFinalPathNameByHandleW(h, destino, len(destino), 0)
        if not 0 < n < len(destino) or os.path.normcase(destino.value) != os.path.normcase("\\\\?\\" + esperado.value):
            return recusar(f"Destino divergente: {destino.value!r} / {str(item.caminho)!r}")
        if not api.GetFileInformationByHandle(h, ctypes.byref(info)):
            return recusar(f"GetFileInformationByHandle: {ctypes.get_last_error()}")
        ticks = (info.alteracao.dwHighDateTime << 32) | info.alteracao.dwLowDateTime
        volume, identidade = info.volume, info.id_alto << 32 | info.id_baixo
        # Python 3.12+ utiliza FILE_ID_INFO quando disponível, inclusive
        # o número de série de 64 bits e identificadores de até 128 bits.
        if sys.version_info >= (3, 12):
            id_info = FileIdInfo()
            if api.GetFileInformationByHandleEx(h, 18, ctypes.byref(id_info), ctypes.sizeof(id_info)):
                volume = id_info.volume
                identidade = int.from_bytes(bytes(id_info.identidade), "little")
        if (info.links != 1 or info.atributos & 0x1415
                or volume != item.dispositivo
                or identidade != item.identidade
                or (info.alto << 32 | info.baixo) != item.tamanho
                or (ticks - 116444736000000000) * 100 != item.modificado):
            return recusar(f"Identidade: {volume}/{item.dispositivo}, {identidade}/{item.identidade}; "
                           f"atributos={info.atributos}, links={info.links}, "
                           f"tamanho={(info.alto << 32 | info.baixo)}/{item.tamanho}, "
                           f"tempo={(ticks - 116444736000000000) * 100}/{item.modificado}")
        excluir = ctypes.c_ubyte(1)
        if not api.SetFileInformationByHandle(h, 4, ctypes.byref(excluir), ctypes.sizeof(excluir)):
            return recusar(f"SetFileInformationByHandle: {ctypes.get_last_error()}")
        return True
    finally:
        api.CloseHandle(h)


def tamanho(n):
    return f"{n / 2**30:.2f} GiB" if n >= 2**30 else f"{n / 2**20:.2f} MiB" if n >= 2**20 else f"{n:,} bytes".replace(",", ".")


STORE_GROUP="Cache da Microsoft Store"

def pasta_store():
    """Raiz fixa do cache, não inclui dados nem configurações do aplicativo."""
    return perfil()/"Packages/Microsoft.WindowsStore_8wekyb3d8bbwe/LocalCache"

def diretorio_store_seguro(pasta):
    """Recusa redirecionamentos em toda a cadeia de diretórios."""
    for parte in (*reversed(pasta.parents),pasta):
        info=parte.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:
            raise OSError("Diretório de cache redirecionado.")

def item_store(caminho,base=None,*,info=None):
    """Metadados de cache antigo, sem abrir o conteúdo."""
    base=pasta_store() if base is None else base
    if not caminho.is_relative_to(base):return None
    if info is None:
        diretorio_store_seguro(caminho.parent)
        info=caminho.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or not info.st_ino
        or getattr(info,"st_file_attributes",0)&0x1415 or info.st_mtime>time.time()-86400):return None
    return Arquivo(STORE_GROUP,caminho,info.st_size,info.st_mtime_ns,info.st_ino,info.st_dev)

def analisar_store(progresso=None):
    """Lista cache antigo e preserva a identidade de cada arquivo para revisão."""
    base=pasta_store();pendentes=[base];itens=[];falhas=0;ultimo=0.0
    while pendentes:
        pasta=pendentes.pop()
        try:
            diretorio_store_seguro(pasta)
            for caminho in pasta.iterdir():
                try:
                    if progresso and time.monotonic()-ultimo>=.3:
                        progresso(0,0,f"Analisando cache da Store · {len(itens)} arquivos elegíveis");ultimo=time.monotonic()
                    info=caminho.lstat()
                    if getattr(info,"st_file_attributes",0)&0x400 or stat.S_ISLNK(info.st_mode):continue
                    if stat.S_ISDIR(info.st_mode):pendentes.append(caminho)
                    else:
                        item=item_store(caminho,base,info=info)
                        if item:itens.append(item)
                except OSError:falhas+=1
        except FileNotFoundError:continue
        except OSError:falhas+=1
    return itens,falhas

def estimar_lixeira():
    """Consulta quantidade e tamanho lógico da Lixeira pela API oficial do shell."""
    from ctypes import wintypes as w
    class Info(ctypes.Structure):
        _fields_=[("cbSize",w.DWORD),("i64Size",ctypes.c_int64),("i64NumItems",ctypes.c_int64)]
    info=Info();info.cbSize=ctypes.sizeof(info)
    fn=ctypes.WinDLL("shell32").SHQueryRecycleBinW
    fn.argtypes=[w.LPCWSTR,ctypes.POINTER(Info)];fn.restype=ctypes.c_long
    if fn(None,ctypes.byref(info))!=0 or info.i64Size<0 or info.i64NumItems<0:raise OSError("Estimativa indisponível.")
    return info.i64NumItems,info.i64Size

def limpar(itens,progresso=None):
    """Revalida e exclui cada arquivo; informa contadores reais quando solicitado."""
    raiz = perfil()
    removidos = total = 0
    ultimo=0.0
    for i,item in enumerate(itens,1):
        try:
            valido=(item_store(item.caminho)==item if item.grupo==STORE_GROUP else
                    item.caminho.parent == pasta_segura(raiz,item.grupo) and candidato(item.grupo,item.caminho,time.time())==item)
            if valido and remover_windows(item):
                removidos += 1
                total += item.tamanho
        except OSError:
            pass
        if progresso and (i==len(itens) or time.monotonic()-ultimo>=0.2):
            progresso(i,len(itens),f"Arquivos: {removidos} removidos · {tamanho(total)}")
            ultimo=time.monotonic()
    pulados = len(itens) - removidos
    estado = "Sem exclusões" if not removidos else "Parcial" if pulados else "Concluído"
    return estado, (f"Arquivos removidos: {removidos} • Tamanho lógico: {tamanho(total)}.\n"
                    f"Ignorados por alteração, indisponibilidade ou uso: {pulados}.")


class Previa(QDialog):
    def __init__(self, parent, arquivos, falhas, extras=()):
        super().__init__(parent)
        self.setWindowTitle("Limpeza completa • Revisão")
        self.resize(740, 470)
        layout = QVBoxLayout(self)
        aviso = QLabel("Arquivos antigos selecionados por categoria. Prefetch: 30 dias, seleção excepcional. "
                       "Caches podem ser recriados. Relatórios de falhas ajudam no diagnóstico. "
                       f"Falhas de leitura: {falhas}.")
        aviso.setWordWrap(True)
        layout.addWidget(aviso)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabels(["Categoria e arquivo", "Tamanho", "Modificado em"])
        cab = self.arvore.header()
        cab.setStretchLastSection(False)
        cab.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in (1, 2):
            cab.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        layout.addWidget(self.arvore)
        self.linhas = []
        for grupo in (*REGRAS,STORE_GROUP):
            lista = [a for a in arquivos if a.grupo == grupo]
            if not lista:continue
            pai = QTreeWidgetItem(self.arvore, [f"{grupo} ({len(lista)})", tamanho(sum(a.tamanho for a in lista))])
            pai.setFlags(pai.flags() | Qt.ItemIsAutoTristate | Qt.ItemIsUserCheckable)
            for a in lista:
                data = time.strftime("%d/%m/%Y", time.localtime(a.modificado / 1e9))
                linha = QTreeWidgetItem(pai, [a.caminho.name, tamanho(a.tamanho), data])
                linha.setCheckState(0, Qt.Unchecked)
                linha.setToolTip(0, str(a.caminho))
                self.linhas.append((linha, a))
        self.arvore.collapseAll()
        self.extras = []
        for chave, descricao, habilitado in extras:
            item=QTreeWidgetItem(self.arvore,[descricao,"Não estimado",""])
            if habilitado:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(0,Qt.Unchecked)
                self.extras.append((item,chave))
            else:
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
        self.resumo = QLabel()
        layout.addWidget(self.resumo)
        rodape = QHBoxLayout()
        layout.addLayout(rodape)
        self.revisar = QPushButton("Revisar exclusão")
        self.revisar.setAutoDefault(False)
        self.revisar.clicked.connect(self.accept)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        selecionar=QPushButton("Selecionar arquivos revisáveis")
        def marcar():
            for linha,a in self.linhas:
                if not a.grupo.startswith("Prefetch"):linha.setCheckState(0,Qt.Checked)
        selecionar.clicked.connect(marcar);rodape.addWidget(selecionar)
        rodape.addStretch()
        rodape.addWidget(cancelar)
        rodape.addWidget(self.revisar)
        # Uma seleção de categoria dispara um sinal por arquivo.
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.atualizar)
        self.arvore.itemChanged.connect(lambda: self.timer.start(0))
        self.atualizar()

    def selecionados(self):
        return [a for linha, a in self.linhas if linha.checkState(0) == Qt.Checked]

    def complementares(self):
        """Retorna somente operações complementares explicitamente marcadas."""
        return [chave for item,chave in self.extras if item.checkState(0)==Qt.Checked]

    def atualizar(self):
        itens = self.selecionados()
        self.revisar.setEnabled(bool(itens or self.complementares()))
        self.resumo.setText(f"{len(itens)} arquivo(s) e {len(self.complementares())} ação(ões) selecionadas • Espaço estimado de arquivos: {tamanho(sum(a.tamanho for a in itens))} • Total encontrado: {tamanho(sum(a.tamanho for _, a in self.linhas))}")


def cache_store():
    """Remove somente arquivos de cache local da Store do perfil atual.
    Não abre a loja, não redefine o aplicativo e não toca LocalState/Settings.
    """
    pasta=perfil()/"Packages/Microsoft.WindowsStore_8wekyb3d8bbwe/LocalCache"

    def verificar_diretorio(diretorio):
        for parte in (*reversed(diretorio.parents),diretorio):
            info=parte.lstat()
            if not stat.S_ISDIR(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:
                raise OSError("Diretório redirecionado; operação recusada.")

    try:
        verificar_diretorio(pasta)
    except FileNotFoundError:
        return "Sem exclusões","Não há pasta de cache local da Store neste perfil."
    removidos=total=ignorados=0
    pendentes=[pasta]
    while pendentes:
        dir_atual=pendentes.pop()
        try:
            verificar_diretorio(dir_atual)
            for caminho in dir_atual.iterdir():
                try:
                    info=caminho.lstat()
                    atributos=getattr(info,"st_file_attributes",0)
                    if atributos&0x1405 or stat.S_ISLNK(info.st_mode):
                        ignorados+=1;continue
                    if stat.S_ISDIR(info.st_mode):
                        pendentes.append(caminho);continue
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or not info.st_ino:
                        ignorados+=1;continue
                    verificar_diretorio(caminho.parent)
                    item=Arquivo("Cache da Store",caminho,info.st_size,info.st_mtime_ns,info.st_ino,info.st_dev)
                    if remover_windows(item):
                        removidos+=1;total+=item.tamanho
                    else:
                        ignorados+=1
                except OSError:
                    ignorados+=1
        except OSError:
            ignorados+=1
    estado="Parcial" if ignorados else "Concluído" if removidos else "Sem exclusões"
    return estado,(f"Cache local da Microsoft Store: {removidos} arquivo(s) removido(s), {tamanho(total)}.\n"
                   f"Ignorados (em uso, protegidos ou indisponíveis): {ignorados}. "
                   "A Store não foi aberta nem redefinida; dados e configurações foram preservados.")


COMPLEMENTARES = {
    "store":"Cache da Microsoft Store",
    "componentes":"Resíduos de atualizações (DISM)",
    "lixeira":"Lixeira de todas as unidades",
}


def analisar_completa(grupos, extras, progresso=None):
    """Reúne prévia de arquivos e diagnóstico DISM; não modifica o sistema."""
    from sistema import analisar_componentes
    arquivos,falhas=(analisar(grupos,progresso) if progresso else analisar(grupos)) if grupos else ([],0)
    rows=[]
    for chave in extras:
        if progresso:progresso(0,0,"Consultando "+COMPLEMENTARES.get(chave,chave))
        if chave not in COMPLEMENTARES:raise ValueError("Categoria inválida.")
        if chave=="store":
            encontrados,erros=analisar_store(progresso) if progresso else analisar_store();arquivos.extend(encontrados);falhas+=erros
        elif chave=="lixeira":
            try:
                n,bytes_=estimar_lixeira()
                rows.append((chave,f"{COMPLEMENTARES[chave]} • {n} item(ns), {tamanho(bytes_)} (estimativa)",n>0))
            except OSError:
                rows.append((chave,COMPLEMENTARES[chave]+" • estimativa indisponível",True))
        elif chave=="componentes":
            try:
                estado,_=analisar_componentes()
                rows.append((chave,COMPLEMENTARES[chave]+(" • recomendado" if estado=="yes" else " • não recomendado ou inconclusivo"),estado=="yes"))
            except Exception:
                rows.append((chave,COMPLEMENTARES[chave]+" • análise indisponível",False))
        else:
            rows.append((chave,COMPLEMENTARES[chave]+" • tamanho a determinar pelo Windows",True))
    return arquivos,falhas,rows


def executar_completa(arquivos, extras, progresso=lambda *_:None):
    """Executa apenas itens revistos, em série; não anuncia sucesso parcial como total."""
    from sistema import limpar_componentes, launch
    if any(g not in ("componentes","lixeira") for g in extras):raise ValueError("Categoria inválida.")
    acoes=[]
    if arquivos:acoes.append(("Arquivos revisados",lambda:limpar(arquivos,progresso)))
    def lixeira():
        """Compara estimativas do shell; não promete causalidade nem bytes físicos."""
        try:antes=estimar_lixeira()
        except OSError:antes=None
        estado,saida=launch("$Clear-RecycleBin -Force")
        try:depois=estimar_lixeira()
        except OSError:depois=None
        if antes is not None and depois is not None:
            saida=f"Redução estimada da Lixeira: {tamanho(max(0,antes[1]-depois[1]))} · {max(0,antes[0]-depois[0])} item(ns)."
        return estado,saida
    funcoes={"store":cache_store,"componentes":limpar_componentes,"lixeira":lixeira}
    for g in dict.fromkeys(extras):acoes.append((COMPLEMENTARES[g],funcoes[g]))
    resultados=[];resumos=[];falha=False
    for i,(nome,fn) in enumerate(acoes):
        progresso(0,0,nome)
        try:
            estado,saida=fn()
            if estado not in ("Executado","Concluído","Sem exclusões","Sem reparo") or (nome=="Arquivos revisados" and estado=="Sem exclusões"):falha=True
            resumos.append(f"{nome}: {estado}"+(" — "+saida.splitlines()[0] if nome in ("Arquivos revisados",COMPLEMENTARES["lixeira"]) and saida else ""));resultados.append(f"{nome}: {estado}\n{saida}")
        except Exception as exc:
            falha=True;resumos.append(f"{nome}: Falha");resultados.append(f"{nome}: Falha\n{exc}")
    return ("Parcial" if falha else "Concluído"),"\n".join(resumos)+"\n\n"+"\n\n".join(resultados)


def limpar_categorias(grupos, extras, progresso=lambda *_:None):
    """Uma autorização; progresso local medido e uma única análise DISM."""
    from sistema import DRIVE, limpar_componentes
    if any(g not in COMPLEMENTARES for g in extras):raise ValueError("Categoria inválida.")
    def livre():
        try:return shutil.disk_usage(DRIVE+"\\").free
        except OSError:return None
    inicio=livre()
    progresso(0,0,"Localizando arquivos elegíveis")
    arquivos,falhas,complementares=analisar_completa(grupos,[g for g in extras if g!="componentes"],progresso)
    selecionados=[chave for chave,_,elegivel in complementares if elegivel]
    estado,saida=executar_completa(arquivos,selecionados,progresso)
    if not arquivos and not selecionados:
        estado,saida="Sem exclusões","Nenhum arquivo elegível encontrado."
    if "componentes" in extras:
        progresso(0,0,"Analisando componentes do Windows · pode demorar vários minutos")
        try:
            def fase(nome,valor=None):
                progresso(0 if valor is None else valor,0 if valor is None else 100,nome)
            st,det=limpar_componentes(progresso=fase)
            if st not in ("Executado","Sem reparo"):estado="Parcial"
            elif estado=="Sem exclusões" and st=="Executado":estado="Concluído"
            resumo,sep,detalhes=saida.partition("\n\n")
            saida=resumo+"\nDISM: "+st+"\n\n"+detalhes+"\n"+det
        except Exception as exc:
            estado="Parcial";saida+="\n\nDISM: "+str(exc)
    notas=[descricao for _,descricao,elegivel in complementares if not elegivel]
    if falhas:
        estado="Parcial";notas.append(f"{falhas} item(ns) ou diretório(s) não consultados.")
    fim=livre()
    if inicio is not None and fim is not None:
        delta=fim-inicio
        resumo,_,detalhes=saida.partition("\n\n")
        saida=f"Espaço livre em {DRIVE} (variação): {'+' if delta>=0 else '-'}{tamanho(abs(delta))} (variação não exclusiva da limpeza).\n"+resumo+"\n\n"+detalhes
    if notas:saida+="\n\n"+"\n".join(notas)
    return estado,saida


class EscolherLimpeza(QDialog):
    """Uma seleção única para as categorias de limpeza; nada é removido ao abrir."""
    def __init__(self,parent):
        super().__init__(parent)
        from componentes import label,button,box,painel
        self.setWindowTitle("Limpeza completa");self.resize(850,545)
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(9)
        painel(l,"Limpeza completa","Escolha as categorias; nenhuma remoção ocorre antes de iniciar.","clean")
        descricoes={
            "Temporários":"Arquivos antigos elegíveis do perfil.",
            "Cache de miniaturas":"Miniaturas que o Windows recria.",
            "Cache de ícones":"Ícones que o Windows recria.",
            "Relatórios de falhas":"Despejos antigos de falhas.",
            "Cache de shaders":"Cache de gráficos elegível.",
            "Relatórios temporários":"Relatórios antigos do Windows.",
            "Temporários do Windows":"Arquivos temporários antigos do sistema.",
            "Prefetch (excepcional)":"Opcional; pode afetar a primeira inicialização de apps.",
        }
        card=box(l);card.addWidget(label("Arquivos e caches","section"))
        grid=QGridLayout();grid.setHorizontalSpacing(16);grid.setVerticalSpacing(6);card.addLayout(grid);self.checks={};self.extra_checks={}
        for i,g in enumerate(REGRAS):
            c=QCheckBox(g);c.setChecked(not g.startswith("Prefetch"))
            col=QVBoxLayout();col.setSpacing(1);col.addWidget(c)
            d=label(descricoes[g],"sub");d.setWordWrap(True);col.addWidget(d)
            grid.addLayout(col,i//2,i%2);self.checks[g]=c
        card=box(l);card.addWidget(label("Limpezas complementares","section"))
        for chave,titulo in COMPLEMENTARES.items():
            c=QCheckBox(titulo);card.addWidget(c);self.extra_checks[chave]=c
            if chave=="componentes":card.addWidget(label("Pode demorar vários minutos; opcional.","sub"))
        aviso=label("Exclusão permanente dos arquivos elegíveis. A Lixeira também é esvaziada se selecionada. Prefetch é excepcional; DISM só limpa quando recomenda.","warning")
        aviso.setWordWrap(True);l.addWidget(aviso);l.addStretch()
        row=QHBoxLayout();self.count=label("","sub");row.addWidget(self.count,1);row.addWidget(button("Cancelar",self.reject))
        self.analisar_btn=button("Iniciar limpeza",self.accept,style="blue");row.addWidget(self.analisar_btn);l.addLayout(row)
        for c in (*self.checks.values(),*self.extra_checks.values()):c.toggled.connect(self.estado)
        self.estado()

    def estado(self,*_):
        n=len(self.grupos())+len(self.extras());self.count.setText(f"{n} de {len(self.checks)+len(self.extra_checks)} categorias selecionadas")
        self.analisar_btn.setEnabled(n>0)

    def grupos(self):
        return [g for g,c in self.checks.items() if c.isChecked()]

    def extras(self):
        return [g for g,c in self.extra_checks.items() if c.isChecked()]
