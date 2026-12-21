"""Ferramentas locais sem gravação de conteúdo no histórico."""
import os
import stat
import hashlib
from collections import defaultdict
from pathlib import Path

from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QImage, QPixmap, QPainter
from PySide6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QPlainTextEdit, QLabel,
    QSpinBox, QPushButton, QFileDialog, QMessageBox,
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
    tamanho = QSpinBox()
    tamanho.setRange(128, 4096)
    tamanho.setValue(512)
    tamanho.setSingleStep(128)
    tamanho.setSuffix(" px")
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
            imagem = imagem_qr(entrada.toPlainText(), tamanho.value())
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
    tamanho.valueChanged.connect(limpar)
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
    if ignorar(raiz.lstat()):
        raise ValueError("Escolha uma pasta local sem redirecionamento.")
    pilha = [raiz]
    grupos = defaultdict(list)
    grandes, vazias, repetidos = [], [], []
    ignorados = economia = 0
    while pilha:
        pasta = pilha.pop()
        try:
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
                                grandes.append((info.st_size, entrada.path))
                            # DirEntry.stat no Windows pode retornar st_nlink=0.
                            # Verifique os links com lstat apenas nos grupos candidatos.
                            if duplicados and info.st_size:
                                grupos[info.st_size].append(entrada.path)
                    except OSError:
                        ignorados += 1
                if vazia and pasta != raiz:
                    vazias.append(str(pasta))
        except OSError:
            ignorados += 1
    for tamanho, caminhos in grupos.items():
        if len(caminhos) < 2:
            continue
        hashes = defaultdict(list)
        for caminho in caminhos:
            try:
                antes = os.lstat(caminho)
                if ignorar(antes) or antes.st_nlink != 1 or antes.st_size != tamanho:
                    ignorados += 1
                    continue
                resumo = hashlib.sha256()
                with open(caminho, "rb") as arq:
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
                repetidos.append(f"{tamanho} bytes por cópia\n" + "\n".join(iguais))
    linhas = [f"Itens ignorados ou inacessíveis: {ignorados}", "Nenhum arquivo foi alterado."]
    if duplicados:
        linhas += [f"Cópias adicionais • tamanho lógico estimado: {economia} bytes",
                   f"Grupos com conteúdo igual: {len(repetidos)}", *repetidos[:500]]
    linhas += [f"Arquivos grandes: {len(grandes)}"]
    linhas.extend(f"{n/1048576:.1f} MiB • {p}" for n,p in sorted(grandes, reverse=True)[:500])
    linhas += [f"Pastas vazias: {len(vazias)}", *vazias[:500], "Exibidos até 500 resultados por categoria."]
    return "\n\n".join(linhas)
