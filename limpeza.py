"""Limpeza seletiva do perfil. Não percorre subpastas nem aceita caminhos da interface."""
import ctypes
import os
import stat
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


def analisar(grupos=None):
    """Analisa categorias permitidas; Prefetch exige seleção explícita."""
    grupos = tuple(g for g in REGRAS if not g.startswith("Prefetch")) if grupos is None else tuple(grupos)
    if any(g not in REGRAS for g in grupos):raise ValueError("Categoria inválida.")
    raiz = perfil()
    agora = time.time()
    arquivos, falhas = [], 0
    for grupo in grupos:
        try:
            pasta = pasta_segura(raiz, grupo)
            for caminho in pasta.iterdir():
                try:
                    item = candidato(grupo, caminho, agora)
                    if item:
                        arquivos.append(item)
                except OSError:
                    falhas += 1
        except FileNotFoundError:
            continue
        except OSError:
            falhas += 1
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
    return f"{n / 1048576:.2f} MiB" if n >= 1048576 else f"{n:,} bytes".replace(",", ".")


def limpar(itens):
    raiz = perfil()
    removidos = total = 0
    for item in itens:
        try:
            if (item.caminho.parent == pasta_segura(raiz, item.grupo)
                    and candidato(item.grupo, item.caminho, time.time()) == item
                    and remover_windows(item)):
                removidos += 1
                total += item.tamanho
        except OSError:
            continue
    pulados = len(itens) - removidos
    estado = "Sem exclusões" if not removidos else "Parcial" if pulados else "Concluído"
    return estado, (f"Arquivos removidos: {removidos} • Tamanho lógico: {tamanho(total)}.\n"
                    f"Ignorados por alteração, indisponibilidade ou uso: {pulados}.")


class Previa(QDialog):
    def __init__(self, parent, arquivos, falhas):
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
        for grupo in REGRAS:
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
        self.resumo = QLabel()
        layout.addWidget(self.resumo)
        rodape = QHBoxLayout()
        layout.addLayout(rodape)
        self.revisar = QPushButton("Revisar exclusão")
        self.revisar.setAutoDefault(False)
        self.revisar.clicked.connect(self.accept)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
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

    def atualizar(self):
        itens = self.selecionados()
        self.revisar.setEnabled(bool(itens))
        self.resumo.setText(f"{len(itens)} selecionados de {len(self.linhas)} • Espaço selecionado: {tamanho(sum(a.tamanho for a in itens))} • Total encontrado: {tamanho(sum(a.tamanho for _, a in self.linhas))}")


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


class EscolherLimpeza(QDialog):
    """Agrupa categorias de arquivo e operações nativas que exigem revisão própria."""
    def __init__(self,parent):
        super().__init__(parent)
        from componentes import label,button
        self.setWindowTitle("Limpeza completa");self.resize(730,430)
        l=QVBoxLayout(self);l.addWidget(label("Limpeza completa","heading"))
        l.addWidget(label("Selecione categorias para análise. Nada será removido nesta etapa.","sub"))
        grid=QGridLayout();l.addLayout(grid);self.checks={};self.modo=None
        for i,g in enumerate(REGRAS):
            c=QCheckBox(g);c.setChecked(not g.startswith("Prefetch"))
            grid.addWidget(c,i//2,i%2);self.checks[g]=c
        l.addWidget(label("Limpezas complementares","section"))
        for title,modo in (("Cache da Microsoft Store","store"),("Resíduos de atualizações (DISM)","componentes"),("Lixeira","lixeira")):
            l.addWidget(button(title,lambda m=modo:self.escolher(m)))
        l.addWidget(label("O espaço das limpezas complementares depende do Windows. Prefetch não é recomendado rotineiramente.","sub"))
        row=QHBoxLayout();row.addStretch();row.addWidget(button("Cancelar",self.reject));row.addWidget(button("Analisar",lambda:self.escolher("arquivos"),style="blue"));l.addLayout(row)
    def escolher(self,modo):
        self.modo=modo
        self.accept()
    def grupos(self):
        return [g for g,c in self.checks.items() if c.isChecked()]
