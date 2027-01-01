import os

# No Windows, use o mesmo backend de fontes e DPI do aplicativo.
# O plugin offscreen não encontra as fontes nativas nesta versão do Qt.
os.environ.setdefault("QT_QPA_PLATFORM", "windows" if os.name == "nt" else "offscreen")
import idioma
idioma.IDIOMA = "pt"
from central import QApplication, STYLE, Window, ACTIONS
from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QDialog, QPushButton, QScrollArea
from dicas import DICAS
from catalogo_acoes import INDICES
from sistema import (PAGES, DRIVE, inventory, plans, activate, diagnosticar_windows,
    reparar_imagem, saude_discos, diagnosticar_rede, package_batch, verificar_lote, package_rows)
import time
import historico

app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
w = Window(False)
w.show()
seen = []
w.start = seen.append
for width, height in ((1280, 720), (1024, 650), (850, 600)):
    w.resize(width, height)
    for i, b in enumerate(w.nav):
        b.click()
        app.processEvents()
        assert w.stack.currentIndex() == i
        page = w.stack.currentWidget()
        assert (w.width(), w.height()) == (width, height), (i, w.size(), w.minimumSizeHint())
        assert isinstance(page,QScrollArea)==(i==INDICES["inicio"]), (width,i)
        areas=([page] if isinstance(page,QScrollArea) else
               [a for a in page.findChildren(QScrollArea,"conteudoModerno") if a.isVisible()])
        for area in areas:
            assert area.horizontalScrollBar().maximum()==0,(width,i,area.widget().minimumSizeHint())
        for item in page.findChildren(QPushButton):
            if item.property("acao") in ACTIONS:
                item.click()
                assert seen[-1] == item.property("acao")
from sistema import GROUPS
# Os setores integrados não executam ações apenas ao navegar.
integrados={"Gerenciar aplicativos","Instalar aplicativos","Aplicativos nativos","Hardware"}
esperados={n for g in GROUPS.values() for n in g}-integrados
assert set(seen)==esperados, ("faltantes",esperados-set(seen),"inesperados",set(seen)-esperados)
# Verificação positiva dos atalhos integrados, em vez de simplesmente excluí-los.
from unittest.mock import patch
from dashboard import ATALHOS
quantidade=len(seen)
for titulo,pagina in (("Programas","programas"),("Hardware","sistema")):
    w.go("inicio")
    next(b for item,b in zip(ATALHOS,w.atalhos_cards) if item[0]==titulo).click()
    app.processEvents()
    assert w.stack.currentIndex()==INDICES[pagina] and len(seen)==quantidade
assert w.sistema_tabs.currentIndex()==0
with patch.object(w,"hardware_detalhes") as detalhes:
    w.hardware_resumo.btn_relatorio.click()
    detalhes.assert_called_once_with("Processador")
w.go("programas")
for nome,idx in (("Gerenciar aplicativos",0),("Instalar aplicativos",1),("Aplicativos nativos",2)):
    w.painel_programas.mostrar_aba(nome)
    assert w.painel_programas.tabs.currentIndex()==idx
print(len(ACTIONS), "ações verificadas sem executar comandos.")
w.resize(1280, 720)
w.go(0)
app.processEvents()
assert w.stack.currentWidget().verticalScrollBar().maximum() == 0
assert w.stack.currentWidget().horizontalScrollBar().maximum() == 0
assert not w.windowIcon().isNull()
# Reproduz a pressão de medidas maiores de texto nas mesmas páginas.
ampliada = Window(False)
ampliada.setStyleSheet(STYLE.replace("13px", "16px"))
ampliada.show()
for width, height in ((1280, 720), (1024, 650), (850, 600)):
    ampliada.resize(width, height)
    for i in range(len(PAGES)):
        ampliada.go(i)
        app.processEvents()
        assert ampliada.size() == QSize(width, height), ("fonte maior", i, ampliada.size())
        pagina=ampliada.stack.currentWidget()
        assert isinstance(pagina,QScrollArea)==(i==INDICES["inicio"])
        areas=([pagina] if isinstance(pagina,QScrollArea) else
               [a for a in pagina.findChildren(QScrollArea,"conteudoModerno") if a.isVisible()])
        for area in areas:
            assert area.horizontalScrollBar().maximum()==0,("fonte maior",width,i)
ampliada.close()
ampliada.deleteLater()
print("Responsividade com fonte ampliada verificada.")
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    historico.DATA = Path(tmp)
    w.logfile = historico.DATA / "teste.jsonl"
    w.complete("Dispositivos", ("Solicitado", "devmgmt.msc"))
    assert w.table.item(0, 1).text() == "Dispositivos"
    w.dispatch("Verificação", "", lambda: ("Solicitado", "simulação"))
    for _ in range(200):
        app.processEvents()
        if not w.jobs:
            break
        time.sleep(0.01)
    assert not w.busy and w.table.item(0, 1).text() == "Verificação"

import sistema
from unittest.mock import patch

assert set(DICAS) == set(ACTIONS)
assert "Capturas" not in ACTIONS and "Economia de energia" not in ACTIONS
assert ACTIONS["Rotas de rede"] == "tracert"
with patch("sistema.ps", return_value=""):
    assert "Consulta parcial" in inventory()
with patch("sistema.ps", return_value='\ufeff{"CPU":"Exemplo"}'):
    assert inventory()["CPU"] == "Exemplo"
guid = "12345678-1234-1234-1234-123456789abc"
assert plans(guid + "  (Alto desempenho) *") == [(guid, "Alto desempenho", "*")]
with patch("sistema.run", side_effect=["", guid]):
    assert "sucesso" in activate(guid, "Plano")[1]
with patch("sistema.run", side_effect=["", "outro"]):
    try:
        activate(guid, "Plano")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Plano sem confirmação")
# Nenhum clique em uma operação administrativa pode executar sem autorização.
del w.start
with patch.object(w, "confirm", return_value=False), patch("operacoes.launch") as call, patch.object(w, "dispatch") as dispatch:
    for n in ("Verificar integridade","Reparar Windows","Limpar cache DNS","Recuperação do Windows","Cancelar desligamento"):
        w.start(n)
    call.assert_not_called()
    dispatch.assert_not_called()
# Manutenção não pode ser sobrescrita por novo despacho.
w.busy = True
w.pending = ("Teste", "")
with patch.object(w, "confirm",return_value=False) as confirm:
    w.start("Reparar Windows")
    confirm.assert_called_once()
    assert not w.fila_espera
with patch.object(w,"confirm",return_value=True):
    w.start("Reparar Windows")
    assert w.fila_espera==["Reparar Windows"]
w.fila_espera.clear()
try:
    w.dispatch("Outra operação", "", lambda:None)
except RuntimeError:
    pass
else:
    raise AssertionError("Despacho concorrente não protegido")
w.busy = False
print("Confirmação e bloqueio seletivo verificados.")

from selecao import Seletor, salvar_favoritos, ler_favoritos
from utilitarios import imagem_qr, analisar_pasta
from threading import Event

with tempfile.TemporaryDirectory() as tmp:
    raiz = Path(tmp)
    arquivo = raiz / "Dados" / "favoritos.json"
    fav = set()
    tela = Seletor(w, "Busca", [("Rede", "Conexões", "rede", "DNS")], favoritos=fav)
    tela.busca.setText("conexoes dns")
    assert tela.abrir.isEnabled()
    tela.extra.click()
    assert fav == {"rede"}
    salvar_favoritos(arquivo, fav)
    assert ler_favoritos(arquivo, {"rede"}) == fav
    arquivo.write_text("incompleto")
    assert not ler_favoritos(arquivo, {"rede"})
    tela.somente.setChecked(True)
    tela.extra.click()
    assert not tela.abrir.isEnabled()
    tela.busca.setText("inexistente")
    assert not tela.extra.isEnabled()
    (raiz / "vazia").mkdir()
    for nome, conteudo in (("a", "123"), ("b", "123"), ("c", "124")):
        (raiz / nome).write_text(conteudo)
    cancelar = Event()
    resumo = analisar_pasta(raiz, 1000, True, cancelar)
    assert "estimado: 3 bytes" in resumo and "Pastas vazias: 1" in resumo, resumo
    assert str(raiz / "c") not in resumo and (raiz / "b").exists()
    for i in range(510):
        (raiz / f"grande-{i:03}.bin").write_bytes(b"x"*(i+1))
    resumo=analisar_pasta(raiz,1,False,cancelar)
    assert "Arquivos grandes: 514" in resumo and "grande-509.bin" in resumo and "grande-000.bin" not in resumo
    cancelar.set()
    assert "cancelada" in analisar_pasta(raiz, 1, True, cancelar)
    qr = imagem_qr("WinOptimus • manutenção", 512)
    assert qr.width() == qr.height() == 512
    assert qr.pixelColor(0, 0) == QColor(Qt.white)
    assert qr.save(str(raiz / "qr.png"), "PNG")

tela = Seletor(w, "Apps", [("A", "Um", "A.Um", ""), ("B", "Dois", "B.Dois", "")], True)
tela.lista.item(0).setCheckState(Qt.Checked)
tela.grupo.setCurrentIndex(2)
tela.lista.item(1).setCheckState(Qt.Checked)
assert tela.selecionados() == ["A.Um", "B.Dois"]
tela.busca.setText("fora do catálogo")
assert not tela.extra.isEnabled()
with patch.object(w, "dispatch") as executar, patch.object(w, "confirm", return_value=False):
    def selecionar():
        dlg = app.activeModalWidget()
        dlg.lista.item(0).setCheckState(Qt.Checked)
        dlg.abrir.click()
    QTimer.singleShot(0, selecionar)
    w.catalogo("Instalar aplicativos", [])
    executar.assert_not_called()

with patch("sistema.ps", return_value="Healthy"), patch("sistema.run", return_value="SFC") as cmd:
    assert diagnosticar_windows()[0] == "Healthy"
    assert cmd.call_count == 1 and cmd.call_args.args[0][-1] == "/verifyonly"
with patch("sistema.ps", return_value="Unknown"), patch("sistema.run") as cmd:
    assert reparar_imagem()[0] == "Sem reparo"
    cmd.assert_not_called()
with patch("sistema.ps", side_effect=["Repairable", "Healthy"]), patch("sistema.run", return_value="OK") as cmd:
    assert reparar_imagem()[0] == "Imagem validada"
    assert cmd.call_args_list[0].args[0][-1] == "/RestoreHealth"
    assert cmd.call_args_list[1].args[0][-1] == "/verifyonly"
with patch("sistema.read_json", return_value=[dict(FriendlyName="Teste", MediaType=4, HealthStatus=1, Size=2**30)]):
    assert "SSD" in saude_discos()[1] and "Atenção" in saude_discos()[1]
with patch("sistema.read_json", return_value=dict(ativas=0, gateway=0, dns=0)):
    assert "cabo" in diagnosticar_rede()[1]
print("Busca, favoritos, catálogo, QR, armazenamento e diagnósticos simulados concluídos.")

# Contrato dos atalhos da versão 1.2 (8d3b4c6).
legado = {
    '3DP Chip': 'chip',
    'Adaptadores de rede': 'ncpa.cpl',
    'Agendador': 'taskschd.msc',
    'Agendar desligamento': 'shutdown',
    'Arquivos temporários': 'ms-settings:storagesense',
    'Ativação': '!cscript.exe //nologo slmgr.vbs /xpr',
    'Atualizar com WinGet': 'upgrade',
    'Buscar pacote': 'search',
    'Cache da Store': 'cache_store',
    'Cancelar desligamento': '!shutdown.exe /a',
    'Conexões ativas': '!netstat.exe -ano',
    'Confiabilidade': 'perfmon.exe /rel',
    'Dados e histórico': 'data',
    'Desinstalar programas': 'appwiz.cpl',
    'Diagnóstico energético': 'energy',
    'DirectX • diagnóstico': 'dxdiag.exe',
    'Dispositivos': 'devmgmt.msc',
    'Estatísticas': '$Get-NetAdapterStatistics|Format-List',
    'Esvaziar lixeira': '$Clear-RecycleBin -Force',
    'Eventos': 'eventvwr.msc',
    'Ferramentas locais': 'tools',
    'Gerenciador de tarefas': 'Taskmgr.exe',
    'Gráficos e HAGS': 'ms-settings:display-advancedgraphics',
    'Hardware': 'info',
    'Hibernação': 'hibernate',
    'Informações de rede': 'backup',
    'Informações do sistema': 'msinfo32.exe',
    'Inicialização': 'ms-settings:startupapps',
    'Instalador DirectX': 'directx',
    'Instalar com WinGet': 'install',
    'Limpar cache DNS': '!ipconfig.exe /flushdns',
    'Limpeza de disco': 'cleanmgr.exe',
    'Memória RAM': 'mdsched.exe',
    'Modo de Jogo': 'ms-settings:gaming-gamemode',
    'Painel de Controle': 'control.exe',
    'Pasta Prefetch': 'prefetch',
    'Pasta do aplicativo': 'root',
    'Pasta temporária': 'temp',
    'Ping': 'ping',
    'Planos de energia': 'power',
    'Políticas de grupo': 'politicas',
    'Ponto de restauração': "$Checkpoint-Computer -Description 'Central de Manutenção' -RestorePointType MODIFY_SETTINGS; Get-ComputerRestorePoint|Sort-Object SequenceNumber|Select-Object -Last 1|Format-List Description,CreationTime",
    'Programas instalados': 'list',
    'Propriedades avançadas': 'advanced',
    'Propriedades do sistema': 'sysdm.cpl',
    'Rastrear rota': 'tracert',
    'Recursos': 'resmon.exe',
    'Recursos opcionais': 'OptionalFeatures.exe',
    'Reparar DISM': 'restore',
    'Reparar SFC': '!sfc.exe /scannow',
    'Segurança': 'windowsdefender:',
    'Serviços': 'services.msc',
    'Som': 'mmsys.cpl',
    'Tela e suspensão': 'ms-settings:powersleep',
    'Temporários Windows': 'wtemp',
    'Verificar DISM': '!Dism.exe /Online /Cleanup-Image /ScanHealth',
    'Verificar SFC': '!sfc.exe /verifyonly',
    'Verificar disco': f"!chkdsk.exe {DRIVE} /scan",
    'Verificação rápida': '$Start-MpScan -ScanType QuickScan',
    'Versão do Windows': 'winver.exe',
    'Windows Update': 'ms-settings:windowsupdate',
    'Xbox Game Bar': 'ms-settings:gaming-gamebar',
}
assert len(legado) == 62
for nome, comando in legado.items():
    if nome not in ("Verificar SFC","Verificar DISM","Reparar SFC","Reparar DISM",
        "Gerenciador de tarefas","Arquivos temporários","Pasta temporária","Temporários Windows","Limpeza de disco","Esvaziar lixeira","Cache da Store","Pasta Prefetch",
        "Atualizar com WinGet","Desinstalar programas","Programas instalados","Rastrear rota","Instalar com WinGet","Instalador DirectX"):
        assert ACTIONS.get(nome) == comando, nome
assert ACTIONS["Limpeza completa"]=="limpeza_completa"
assert ACTIONS["Gerenciar aplicativos"]=="programas"
print("Comandos preservados; quatro ações SFC/DISM unificadas.")

# A troca de filtros não pode deixar operações marcadas após limpar a seleção.
tela.limpar.click()
assert not tela.selecionados() and not tela.abrir.isEnabled()
assert tela.extra.isEnabled()
with patch("sistema.package", side_effect=[("Executado", "ok"), RuntimeError("indisponível")]) as pacote:
    etapas = []
    estado, texto = package_batch("upgrade", ["A.Um", "A.Um", "B.Dois"],
                                  progresso=lambda *args: etapas.append(args))
    assert estado == "Falha parcial" and "B.Dois • Falha" in texto
    assert etapas == [(0, 2, "A.Um"), (1, 2, "B.Dois")]
    assert pacote.call_count == 2

with patch("sistema.launch") as executar:
    try:
        verificar_lote(["Verificar SFC", "Reparar SFC"], Event(), None)
    except ValueError:
        pass
    else:
        raise AssertionError("Reparo aceito sem autorização")
    executar.assert_not_called()

with patch("sistema.package") as pacote:
    try:
        package_batch("install", ["A.Um", "--force"])
    except ValueError:
        pass
    else:
        raise AssertionError("ID inválido aceito")
    pacote.assert_not_called()

with tempfile.TemporaryDirectory() as tmp, patch.object(w, "confirm", return_value=True), patch(
    "visual.resultado"
) as mostrar:
    historico.DATA = Path(tmp)
    w.logfile = historico.DATA / "historico.jsonl"
    liberado = Event()
    def simular(modo, ident):
        assert liberado.wait(4)
        return "Executado", "detalhe privado simulado"
    with patch("sistema.package", side_effect=simular) as pacote:
        w.revisar_fila("Instalar aplicativos", "install", ["A.Um", "B.Dois"])
        for _ in range(200):
            app.processEvents()
            if "A.Um" in w.etapa.text():
                break
            time.sleep(.005)
        assert "1 de 2" in w.etapa.text()
        w.parar.click()
        liberado.set()
        for _ in range(200):
            app.processEvents()
            if not w.jobs and not w.busy:
                break
            time.sleep(.005)
        assert not w.jobs and not w.busy
        pacote.assert_called_once_with("install", "A.Um")
        assert "detalhe privado simulado" in mostrar.call_args.args[4]
        historico = w.logfile.read_text(encoding="utf8")
        assert "Interrompido" in historico and "B.Dois" in historico
        assert "detalhe privado simulado" not in historico
print("Fila, progresso, autorização, interrupção e privacidade do histórico verificados.")

for cabecalho in [("Nome", "Id", "Versão"), ("Name", "Id", "Version")]:
    tabela = "\n".join([
        "{:<18}{:<20}{}".format(*cabecalho), "-" * 54,
        "{:<18}{:<20}{}".format("VLC", "VideoLAN.VLC", "3.0"),
        "{:<18}{:<20}{}".format("Truncado", "Vendor.Incom…", "1.0"),
        "{:<18}{:<20}{}".format("Linha longa", "Vendor.ABCDEFGHIJKLMNOP", "1.0"),
        "2 atualizações disponíveis.",
    ])
    with patch("sistema.package", return_value=("Executado", tabela)):
        assert package_rows("list") == [["VLC", "VideoLAN.VLC", "3.0"]]
print("Leitura do WinGet validada com dados simulados em português e inglês.")

import limpeza
with tempfile.TemporaryDirectory() as tmp:
    raiz = Path(tmp)
    antigo = time.time() - 40 * 86400
    def criar(nome, idade=antigo):
        arquivo = raiz / nome
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_bytes(b"1234")
        os.utime(arquivo, (idade, idade))
        return arquivo
    alvo = criar("Temp/antigo.tmp")
    recente = criar("Temp/recente.tmp", time.time())
    criar("Temp/documento.txt")
    criar("Temp/projeto/ignorar.tmp")
    criar("Microsoft/Windows/Explorer/thumbcache_a.db")
    criar("Microsoft/Windows/Explorer/iconcache_a.db")
    criar("Microsoft/Windows/Explorer/usuario.db")
    criar("CrashDumps/app.dmp")
    if os.name != "nt":
        (raiz / "Temp/atalho.tmp").symlink_to(alvo)
        os.link(criar("Temp/link.tmp"), raiz / "copia.tmp")
    with patch("limpeza.perfil", return_value=raiz):
        itens, falhas = limpeza.analisar(tuple(g for g in limpeza.REGRAS if g not in ("Temporários do Windows", "Prefetch (excepcional)")))
        assert len(itens) == 4 and not falhas, (itens, falhas)
        assert len({a.grupo for a in itens}) == 4
        dlg = limpeza.Previa(w, itens, falhas)
        assert not dlg.selecionados() and not dlg.revisar.isEnabled()
        dlg.arvore.topLevelItem(0).setCheckState(0, Qt.Checked)
        app.processEvents()
        assert dlg.revisar.isEnabled() and "4 bytes" in dlg.resumo.text()
        assert dlg.selecionados()[0].caminho == alvo
        dlg.reject()
        assert alvo.is_file()
        alvo.write_bytes(b"mudou")
        with patch("limpeza.remover_windows", return_value=False) as remover:
            assert limpeza.limpar(dlg.selecionados())[0] == "Sem exclusões"
            remover.assert_not_called()
            estado, msg = limpeza.limpar(itens)
            assert remover.call_count == 3 and str(raiz) not in msg
        assert recente.is_file() and alvo.read_bytes() == b"mudou"
        if os.name == "nt":
            # Exercita a API real exclusivamente num arquivo de teste descartável.
            amostra = criar("Temp/controle.tmp")
            registro = limpeza.candidato("Temporários", amostra, time.time())
            diagnostico = []
            remover_real = limpeza.remover_windows
            with patch("limpeza.remover_windows", side_effect=lambda item: remover_real(item, diagnostico)):
                assert limpeza.limpar([registro])[0] == "Concluído" and not amostra.exists(), diagnostico
print("Prévia, categorias, filtros de idade e revalidação da limpeza verificados.")

with tempfile.TemporaryDirectory() as tmp, patch("limpeza.perfil", return_value=Path(tmp)):
    raiz = Path(tmp)
    criar("Temp/primeiro.tmp")
    criar("Temp/segundo.tmp")
    itens, falhas = limpeza.analisar(tuple(g for g in limpeza.REGRAS if g not in ("Temporários do Windows", "Prefetch (excepcional)")))
    assert len(itens) == 2
    with patch("limpeza.remover_windows", side_effect=[True, PermissionError()]):
        estado, mensagem = limpeza.limpar(itens)
        assert estado == "Parcial" and "4 bytes" in mensagem and "primeiro" not in mensagem
    # A seleção de categorias constitui a autorização única da limpeza completa.
    with patch.object(w,"confirm") as confirmar,patch.object(w,"dispatch") as despachar:
        QTimer.singleShot(0,lambda:app.activeModalWidget().reject())
        w.start("Limpeza completa")
        despachar.assert_not_called()
        QTimer.singleShot(0,lambda:app.activeModalWidget().accept())
        w.start("Limpeza completa")
        despachar.assert_called_once()
        assert despachar.call_args.args[1]=="limpeza_lote"
        confirmar.assert_not_called()
    assert all(a.caminho.exists() for a in itens)
print("Autorização única e limpeza parcial simulada verificados.")
