"""Ilustrações locais da proposta visual oficial, sem dependência externa.

A imagem é decorativa: nunca representa o hardware efetivamente instalado,
uma medição de desempenho ou uma certificação de segurança.
"""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel,QSizePolicy

PASTA = Path(__file__).resolve().parent / "icones" / "redesign"


def ilustracao(nome, largura, altura):
    """Carrega arte estática local preservando proporção e tamanho lógico."""
    arte = QLabel()
    arte.setObjectName("ilustracaoRedesign")
    arte.setAlignment(Qt.AlignCenter)
    arte.setSizePolicy(QSizePolicy.Fixed,QSizePolicy.Fixed)
    arte.setFixedSize(largura,altura)
    pix = QPixmap(str(PASTA / (nome + ".png")))
    if not pix.isNull():
        arte.setPixmap(pix.scaled(largura,altura,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    arte.setAccessibleName("Ilustração de " + nome)
    arte.setToolTip("Ilustração visual; não representa uma leitura do sistema.")
    return arte
