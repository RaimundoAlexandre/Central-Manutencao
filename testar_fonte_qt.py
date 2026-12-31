"""Pré-validação de capturas Qt: fonte Windows real, sem aceitar desenhos de glifos ausentes."""
import os
from pathlib import Path
from PySide6.QtGui import QFont,QFontDatabase,QRawFont
from PySide6.QtWidgets import QApplication


def verificar_fonte():
    """Registra as fontes instaladas no runner e comprova suporte a português e números."""
    if os.name=="nt":
        pasta=Path(os.environ["WINDIR"])/"Fonts"
        for nome in ("segoeui.ttf","segoeuib.ttf","seguisb.ttf"):
            arquivo=pasta/nome
            if arquivo.is_file():
                QFontDatabase.addApplicationFont(str(arquivo))
    fonte=QRawFont.fromFont(QFont("Segoe UI",13))
    assert fonte.isValid() and all(fonte.glyphIndexesForString("WinOptimus 0123456789 áéíóúãõç")), (
        "Fonte inválida: a captura exibiria caracteres ausentes.",QApplication.platformName())
    print("Fonte legível:",fonte.familyName(),"plataforma:",QApplication.platformName())


if __name__=="__main__":
    app=QApplication([])
    verificar_fonte()
