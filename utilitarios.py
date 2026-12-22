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


def gerar_qr(parent):
    janela = QDialog(parent)
    janela.setWindowTitle("Gerar QR Code • offline")
    coluna = QVBoxLayout(janela)
    entrada = QPlainTextEdit()
    entrada.setPlaceholderText("Digite um texto ou cole um endereço…")
    entrada.setMaximumHeight(90)
    coluna.addWidget(entrada)
    # Resoluções fechadas evitam dimensões inválidas; imagem_qr valida a densidade.
    tamanho = QComboBox()
    for px in (128, 256, 512, 1024, 2048):
        tamanho.addItem(f"{px} × {px} px", px)
    tamanho.setCurrentIndex(tamanho.findData(512))
    coluna.addWidget(tamanho)
    previa = QLabel("A prévia aparecerá aqui")
    previa.setAlignment(Qt.AlignCenter)
    previa.setMinimumSize(360, 230)
    coluna.addWidget(previa)
    botoes = QHBoxLayout()
    coluna.addLayout(botoes)
    gerar, copiar, salvar = [QPushButton(n) for n in ("Gerar", "Copiar", "Salvar PNG")]
    for botao in (gerar, copiar, salvar):
        botoes.addWidget(botao)
    imagem = None

    def limpar():
        nonlocal imagem
        imagem = None
        previa.clear()
        copiar.setEnabled(False)
        salvar.setEnabled(False)

    def atualizar():
        nonlocal imagem
        try:
            imagem = imagem_qr(entrada.toPlainText(), tamanho.currentData())
        except ValueError as erro:
            previa.setText(str(erro))
            return
        previa.setPixmap(QPixmap.fromImage(imagem).scaled(224, 224, Qt.KeepAspectRatio))
        copiar.setEnabled(True)
        salvar.setEnabled(True)

    def exportar():
        arquivo, _ = QFileDialog.getSaveFileName(janela, "Salvar QR Code", "qr.png", "PNG (*.png)")
        if arquivo and not imagem.save(arquivo, "PNG"):
            QMessageBox.warning(janela, "QR Code", "Falha ao salvar a imagem.")

    entrada.textChanged.connect(limpar)
    tamanho.currentIndexChanged.connect(limpar)
    gerar.clicked.connect(atualizar)
    copiar.clicked.connect(lambda: QApplication.clipboard().setImage(imagem))
    salvar.clicked.connect(exportar)
    limpar()
    janela.exec()
    janela.deleteLater()


def ignorar(info):
    # Evita junções, links e arquivos offline que exigiriam download.
    return (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_file_attributes", 0) &
            (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE))


def analisar_pasta(raiz, minimo, duplicados, cancelar):
    raiz = Path(raiz)
    if not raiz.is_absolute() or (os.name=="nt" and raiz.drive.startswith("\\")) or any(
            ignorar(p.lstat()) for p in (*reversed(raiz.parents),raiz)):
        raise ValueError("Escolha uma pasta local sem redirecionamento.")
    pilha = [raiz]
    grupos = defaultdict(list)
    grandes, vazias, repetidos = [], [], []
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
                    repetidos.append(f"{tamanho} bytes por cópia • {len(iguais)} arquivos\n" + "\n".join(iguais[:500]) + ("\n…demais caminhos omitidos." if len(iguais)>500 else ""))
    linhas = [f"Itens ignorados ou inacessíveis: {ignorados}", "Nenhum arquivo foi alterado."]
    if duplicados:
        linhas += [f"Cópias adicionais • tamanho lógico estimado: {economia} bytes",
                   f"Grupos com conteúdo igual: {total_repetidos}", *repetidos]
    linhas += [f"Arquivos grandes: {total_grandes}"]
    linhas.extend(f"{n/1048576:.1f} MiB • {p}" for n,p in sorted(grandes, reverse=True)[:500])
    linhas += [f"Pastas vazias: {total_vazias}", *vazias, "Exibidos até 500 resultados por categoria."]
    return "\n\n".join(linhas)
