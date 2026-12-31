"""Ferramentas locais sem gravação de conteúdo no histórico."""
import os
import stat
import hashlib
import heapq
from collections import defaultdict
from pathlib import Path

from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QImage, QPixmap, QPainter
from PySide6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QPlainTextEdit, QLabel,
    QComboBox, QPushButton, QFileDialog, QMessageBox,
)


def imagem_qr(texto, tamanho):
    import qrcode
    from qrcode.exceptions import DataOverflowError
    if not texto.strip():
        raise ValueError("Digite um texto ou endereço.")
    codigo = qrcode.QRCode(border=4)
    codigo.add_data(texto.encode("utf8"))
    try:
        matriz = codigo.get_matrix()
    except DataOverflowError:
        raise ValueError("O conteúdo é grande demais para um QR Code.") from None
    passo = tamanho // len(matriz)
    if passo < 2:
        raise ValueError("Aumente a resolução para este conteúdo.")
    margem = (tamanho - passo * len(matriz)) // 2
    imagem = QImage(tamanho, tamanho, QImage.Format_RGB32)
    imagem.fill(Qt.white)
    with QPainter(imagem) as pintor:
        for y, linha in enumerate(matriz):
            for x, ativo in enumerate(linha):
                if ativo:
                    pintor.fillRect(QRect(margem+x*passo, margem+y*passo, passo, passo), Qt.black)
    return imagem


class TelaQR(QDialog):
    """Gera localmente e só oferece copiar/salvar após uma imagem válida."""
    def __init__(self,parent):
        super().__init__(parent)
        from componentes import painel,box,label,button
        self.setWindowTitle("Gerar QR Code • offline");self.resize(850,480)
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(10)
        painel(layout,"Gerar QR Code","Crie códigos offline; o conteúdo não é enviado nem registrado.","qr")
        row=QHBoxLayout();layout.addLayout(row,1)
        entrada=box(row,weight=1);entrada.addWidget(label("Conteúdo","section"))
        self.entrada=QPlainTextEdit();self.entrada.setPlaceholderText("Digite um texto ou cole um endereço…");entrada.addWidget(self.entrada,1)
        entrada.addWidget(label("Resolução da imagem","sub"))
        self.tamanho=QComboBox()
        for px in (128,256,512,1024,2048):self.tamanho.addItem(f"{px} × {px} px",px)
        self.tamanho.setCurrentIndex(self.tamanho.findData(512));entrada.addWidget(self.tamanho)
        entrada.addWidget(button("Gerar QR Code",self.atualizar,style="blue"))
        card=box(row,weight=1);card.addWidget(label("Prévia","section"))
        self.previa=QLabel();self.previa.setAlignment(Qt.AlignCenter);self.previa.setMinimumSize(260,250);self.previa.setWordWrap(True);card.addWidget(self.previa,1)
        self.status=label("","sub");self.status.setWordWrap(True);card.addWidget(self.status)
        rodape=QHBoxLayout();layout.addLayout(rodape)
        self.copiar=button("Copiar imagem",lambda:QApplication.clipboard().setImage(self.imagem) if self.imagem is not None else None)
        self.salvar=button("Salvar PNG",self.exportar,style="blue")
        rodape.addWidget(self.copiar);rodape.addWidget(self.salvar);rodape.addStretch();rodape.addWidget(button("Fechar",self.reject))
        self.entrada.textChanged.connect(self.limpar);self.tamanho.currentIndexChanged.connect(self.limpar);self.limpar()

    def limpar(self):
        """Invalida a prévia ao mudar conteúdo ou resolução."""
        self.imagem=None;self.previa.setText("A prévia aparecerá aqui");self.status.clear()
        self.copiar.setEnabled(False);self.salvar.setEnabled(False)

    def atualizar(self):
        """Gera sem alterar arquivos e bloqueia cópia de resultados antigos."""
        self.limpar()
        try:self.imagem=imagem_qr(self.entrada.toPlainText(),self.tamanho.currentData())
        except ValueError as e:self.status.setText(str(e));return
        self.previa.setPixmap(QPixmap.fromImage(self.imagem).scaled(244,244,Qt.KeepAspectRatio,Qt.FastTransformation))
        self.status.setText(f"{self.imagem.width()} × {self.imagem.height()} px • Pronto")
        self.copiar.setEnabled(True);self.salvar.setEnabled(True)

    def exportar(self):
        """Salva apenas a imagem atual, com caminho escolhido explicitamente."""
        if self.imagem is None:return
        arquivo,_=QFileDialog.getSaveFileName(self,"Salvar QR Code","qr.png","PNG (*.png)")
        if arquivo and not self.imagem.save(arquivo,"PNG"):QMessageBox.warning(self,"QR Code","Falha ao salvar a imagem.")


def gerar_qr(parent):
    """Mantém o contrato da ação já existente."""
    janela=TelaQR(parent);janela.exec();janela.deleteLater()


def ignorar(info):
    # Evita junções, links e arquivos offline que exigiriam download.
    return (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_file_attributes", 0) &
            (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE))


def analisar_pasta(raiz, minimo, duplicados, cancelar, estruturado=False):
    """Análise somente leitura; mantém relatório textual e oferece dados para a UI."""
    raiz = Path(raiz)
    if not raiz.is_absolute() or (os.name=="nt" and raiz.drive.startswith("\\")) or any(
            ignorar(p.lstat()) for p in (*reversed(raiz.parents),raiz)):
        raise ValueError("Escolha uma pasta local sem redirecionamento.")
    if os.name=="nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(raiz.anchor) not in (2,3):
            raise ValueError("Escolha uma unidade local acessível.")
    pilha = [raiz]
    grupos = defaultdict(list)
    grandes, vazias, repetidos = [], [], []
    grupos_duplicados = []
    ignorados = economia = total_grandes = total_vazias = total_repetidos = 0
    while pilha:
        if cancelar.is_set():return "Análise cancelada."
        pasta = Path(pilha.pop())
        try:
            if ignorar(pasta.lstat()):
                ignorados+=1;continue
            with os.scandir(pasta) as entradas:
                vazia = True
                for entrada in entradas:
                    if cancelar.is_set():
                        return "Análise cancelada."
                    vazia = False
                    try:
                        info = entrada.stat(follow_symlinks=False)
                        if ignorar(info):
                            ignorados += 1
                        elif stat.S_ISDIR(info.st_mode):
                            pilha.append(entrada.path)
                        elif stat.S_ISREG(info.st_mode):
                            if info.st_size >= minimo:
                                total_grandes+=1
                                item=(info.st_size,entrada.path)
                                if len(grandes)<500:heapq.heappush(grandes,item)
                                elif item>grandes[0]:heapq.heapreplace(grandes,item)
                            # DirEntry.stat no Windows pode retornar st_nlink=0.
                            # Verifique os links com lstat apenas nos grupos candidatos.
                            if duplicados and info.st_size:
                                grupos[info.st_size].append(entrada.path)
                    except OSError:
                        ignorados += 1
                if vazia and pasta != raiz:
                    total_vazias+=1
                    if len(vazias)<500:vazias.append(str(pasta))
        except OSError:
            ignorados += 1
    caminhos_exibidos=0
    for tamanho, caminhos in grupos.items():
        if len(caminhos) < 2:
            continue
        hashes = defaultdict(list)
        for caminho in caminhos:
            if cancelar.is_set():return "Análise cancelada."
            try:
                antes = os.lstat(caminho)
                if ignorar(antes) or antes.st_nlink != 1 or antes.st_size != tamanho:
                    ignorados += 1
                    continue
                resumo = hashlib.sha256()
                with open(caminho, "rb") as arq:
                    aberto=os.fstat(arq.fileno())
                    if (ignorar(aberto) or aberto.st_nlink!=1 or not stat.S_ISREG(aberto.st_mode)
                            or (aberto.st_dev,aberto.st_ino,aberto.st_mtime_ns,aberto.st_size)!=
                            (antes.st_dev,antes.st_ino,antes.st_mtime_ns,antes.st_size)):
                        ignorados+=1;continue
                    while bloco := arq.read(1024 * 1024):
                        if cancelar.is_set():
                            return "Análise cancelada."
                        resumo.update(bloco)
                depois = os.lstat(caminho)
                if (not ignorar(depois) and depois.st_nlink == 1
                        and (antes.st_dev, antes.st_ino, antes.st_mtime_ns, tamanho)
                        == (depois.st_dev, depois.st_ino, depois.st_mtime_ns, depois.st_size)):
                    hashes[resumo.digest()].append(caminho)
                else:
                    ignorados += 1
            except OSError:
                ignorados += 1
        for iguais in hashes.values():
            if len(iguais) > 1:
                economia += tamanho * (len(iguais)-1)
                total_repetidos+=1
                if len(repetidos)<500:
                    # Limita a apresentação, não a contagem nem a economia calculada.
                    limite=min(500,max(0,5000-caminhos_exibidos))
                    caminhos_exibidos+=min(limite,len(iguais))
                    grupos_duplicados.append({"tamanho":tamanho,"quantidade":len(iguais),"caminhos":iguais[:limite]})
                    repetidos.append(f"{tamanho} bytes por cópia • {len(iguais)} arquivos\n" + "\n".join(iguais[:limite]) + ("\n…demais caminhos omitidos." if len(iguais)>limite else ""))
    linhas = [f"Itens ignorados ou inacessíveis: {ignorados}", "Nenhum arquivo foi alterado."]
    if duplicados:
        linhas += [f"Cópias adicionais • tamanho lógico estimado: {economia} bytes",
                   f"Grupos com conteúdo igual: {total_repetidos}", *repetidos]
    linhas += [f"Arquivos grandes: {total_grandes}"]
    linhas.extend(f"{n/1048576:.1f} MiB • {p}" for n,p in sorted(grandes, reverse=True)[:500])
    linhas += [f"Pastas vazias: {total_vazias}", *vazias, "Exibidos até 500 resultados por categoria e 5.000 caminhos de arquivos duplicados."]
    texto="\n\n".join(linhas)
    if estruturado:
        return {"raiz":str(raiz),"grandes":sorted(grandes,reverse=True)[:500],"vazias":vazias,"repetidos":repetidos,"grupos_duplicados":grupos_duplicados,
                "total_grandes":total_grandes,"total_vazias":total_vazias,"total_repetidos":total_repetidos if duplicados else None,
                "economia":economia if duplicados else None,"ignorados":ignorados,"texto":texto}
    return texto
