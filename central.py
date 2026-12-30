"""Ponto de entrada WinOptimus. Mantém a interface pública usada pelos testes."""
import ctypes
import sys

# O auxiliar usa somente Win32; não inicia Qt, atualização ou mutex da interface.
if __name__=="__main__" and len(sys.argv)>=3 and sys.argv[1]=="--run-restricted":
    from processo_restrito import executar_argumentos
    sys.exit(executar_argumentos(sys.argv[2:]))
from PySide6.QtCore import QLocale, QLibraryInfo, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox
from janela import Window
from tema import STYLE, ler_tema, aplicar_tema
from sistema import ACTIONS, admin
from versao import APP_MUTEX

if __name__ == "__main__":
    admin()
    if len(sys.argv) == 8 and sys.argv[1] == "--apply-incremental":
        from aplicar_incremental import apply
        sys.exit(apply(sys.argv[2:]))
    app = QApplication(sys.argv)
    # Impede instalação/atualização concorrente e duas instâncias ativas.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    ctypes.set_last_error(0)
    app_mutex = kernel.CreateMutexW(None, False, APP_MUTEX)
    if not app_mutex or ctypes.get_last_error() == 183:
        QMessageBox.information(None, "WinOptimus", "O WinOptimus já está aberto ou não pôde iniciar.")
        sys.exit(1)
    app.setStyle("Fusion")
    aplicar_tema(app,ler_tema())
    qt_translator = QTranslator()
    if qt_translator.load(QLocale.system(), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_translator)
    win = Window()
    screen = app.primaryScreen().availableGeometry()
    win.resize(min(1280, screen.width() - 20), min(720, screen.height() - 50))
    win.show()
    if len(sys.argv) == 4 and sys.argv[1] == "--update-probe":
        from aplicar_incremental import probe
        probe(win, app, sys.argv[2], sys.argv[3])
    sys.exit(app.exec())
