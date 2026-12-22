"""Coordenação das ações, confirmações, filas e resultados do Windows."""
import re
import time
import subprocess as sp
import psutil
from threading import Event
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QInputDialog,
    QMessageBox, QProgressBar, QVBoxLayout, QHBoxLayout)
import limpeza
import manutencao
import registro
import residuos
import smart
import ferramentas as ferramentas_ext
from componentes import button, label
from dicas import DICAS
from desempenho import TelaDesempenho
from idioma import tr
from midia import midia
from recuperacao import recuperar
from selecao import Seletor, CATALOGO, CATALOGO_EXTRA
from utilitarios import gerar_qr, analisar_pasta
from sistema import (ACTIONS, DRIVE, SYS, VERIFICACOES, activate, advanced,
    analisar_componentes, change_net, diagnosticar_rede, executar_fila,
    integridade_windows, inventory, launch, limpar_componentes, package,
    package_batch, package_rows, plans, run, verificar_defender, verificar_lote)

# Apresenta pacotes para seleção, sem iniciar instalação automaticamente.
def catalogo(self, name, rows):
    instalados = {r[1].casefold() for r in rows}
    registros = []
    for grupo, apps in CATALOGO.items():
        for titulo, ident in apps.items():
            suffix = "  •  Instalado" if ident.casefold() in instalados else ""
            registros.append((grupo, titulo + suffix, ident, ident))
    extras=[(grupo,titulo+("  •  Instalado" if ident.casefold() in instalados else ""),ident,ident)
            for grupo,apps in CATALOGO_EXTRA.items() for titulo,ident in apps.items()]
    dlg = Seletor(self, "Instalar aplicativos", registros, pacotes=True, mais=extras)
    if not rows:
        dlg.setWindowTitle("Instalar aplicativos • inventário indisponível")
    if dlg.exec():
        term = dlg.consulta
        ids = dlg.selecionados()
        if term:
            self.dispatch(name, "packages:install", lambda: package_rows("search", term))
        elif ids:
            self.revisar_fila(name, "install", ids)
    dlg.deleteLater()

# Atualiza o indicador de progresso com a etapa real da fila.
def mostrar_etapa(self, indice, total, nome):
    if not self.busy or self.pending[1] not in ("fila","sequencia"):
        return
    barra = self.progress.findChild(QProgressBar)
    barra.setRange(0, total)
    barra.setValue(indice)
    barra.setTextVisible(False)
    self.etapa.setText(f"Etapa {indice+1} de {total} • {nome} ({indice} concluída(s))")
    if self.pending[1]=="sequencia":
        for k,(line,title) in enumerate(self.etapas_ui):
            prefix="✓" if k<indice else "●" if k==indice else "○"
            line.setText(prefix+"  "+title)
            line.setStyleSheet("color:"+("#82d9bb" if k<indice else "#91bdf9" if k==indice else "#929eae"))
    self.status.setText(f"Etapa {indice+1} de {total} • {nome[:40]}")
    if indice + 1 == total and self.pending[1]=="fila":
        self.parar.setEnabled(False)

# Exibe as operações selecionadas e aguarda confirmação antes de executar.
def revisar_fila(self, name, modo, ids):
    itens = list(dict.fromkeys(ids))
    if not itens:
        return
    verbo = {"install": "Instalar", "upgrade": "Atualizar", "uninstall": "Desinstalar", "verificar": "Verificar sem reparar"}[modo]
    if not self.confirm(f"{verbo} em sequência ({len(itens)})?\n\n" + "\n".join(itens)):
        return
    cancelar = Event()
    def executar():
        if modo == "verificar":
            return verificar_lote(itens, cancelar, self.andamento.emit)
        if modo == "uninstall":
            return executar_fila(itens, residuos.desinstalar, cancelar, self.andamento.emit)
        return package_batch(modo, itens, cancelar, self.andamento.emit)
    self.dispatch(name, "fila", executar)
    self.etapa.setText("Preparando operações…")
    self.parar = button("Parar após a etapa atual", cancelar.set)
    self.parar.clicked.connect(lambda: self.parar.setEnabled(False))
    self.parar.clicked.connect(lambda: self.parar.setText("Parada solicitada"))
    self.parar.setVisible(len(itens) > 1)
    self.progress.layout().addWidget(self.parar)

# Transforma a seleção do usuário em uma fila para revisão.
def selecionar_operacoes(self, name, modo, registros):
    dlg = Seletor(self, name, registros, pacotes=True, remoto=False, app_icons=modo!="verificar")
    if dlg.exec():
        self.revisar_fila(name, modo, dlg.selecionados())
    dlg.deleteLater()

# Encaminha cada ação pela regra correspondente e mantém as confirmações de segurança.
def start(self, name):
    cmd = ACTIONS[name]
    from integradas import CONSULTAS, TelaIntegrada
    if name in CONSULTAS:
        # Consultas são independentes; o painel bloqueia suas alterações enquanto
        # uma manutenção principal está ativa (inclusive os atalhos avançados).
        dlg = TelaIntegrada(self, name)
        dlg.exec()
        dlg.deleteLater()
        return
    # Abrir um cartão nunca inicia uma alteração. Consultas e ferramentas locais
    # que já têm sua própria interface também ficam acessíveis durante manutenção.
    independentes = {"qr", "buscar_arquivos", "info", "arquivos_bloqueados"}
    if self.busy and (cmd not in independentes or (cmd == "info" and not self.hw)):
        self.status.setText("Operação em andamento: " + self.pending[0])
        self.status.show()
        if self.progress:
            self.progress.show()
        return
    if cmd not in independentes | {"politicas", "privacidade_windows", "apps_nativos", "winsat", "fila", "registro", "programas", "limpeza_completa", "main.cpl"}:
        if not self.confirm(DICAS.get(name, name) + "\n\nA operação só começa após sua confirmação.", "Iniciar"):
            return
    if cmd == "main.cpl":
        from mouse import TelaMouse
        dlg=TelaMouse(self);dlg.exec();dlg.deleteLater()
        return
    if cmd == "mrt.exe" and not (SYS / cmd).is_file():
        self.showtext(name, "O MRT não está disponível neste Windows. Consulte a ferramenta Segurança para abrir o Microsoft Defender.")
        return
    if (
        cmd.endswith((".msc", ".cpl", ".exe"))
        and not cmd.startswith(("!", "$"))
        and cmd != "mdsched.exe"
        or cmd.startswith(("ms-settings:", "windowsdefender:"))
        or cmd in ("temp", "wtemp", "prefetch", "tools", "root", "data")
    ):
        try:
            result = launch(cmd)
        except Exception as exc:
            result = exc
        self.complete(name, result)
        return
    if cmd == "info" and self.hw and (self.busy or "Consulta parcial" not in self.hw):
        self.details(self.hw)
        return
    if cmd in ("buscar_arquivos", "arquivos_bloqueados"):
        if cmd == "buscar_arquivos":
            from buscar_arquivos import TelaBusca as Tela
        else:
            from arquivos_bloqueados import TelaBloqueios as Tela
        dlg=Tela(self)
        dlg.exec()
        dlg.deleteLater()
        return
    if cmd in ("privacidade_windows", "apps_nativos"):
        if cmd == "privacidade_windows":
            from privacidade_windows import TelaPrivacidade as Tela
        else:
            from apps_nativos import TelaAppsNativos as Tela
        dlg = Tela(self)
        dlg.exec()
        dlg.deleteLater()
        return
    if cmd == "politicas":
        from politicas import TelaPoliticas
        dlg = TelaPoliticas(self)
        dlg.exec()
        dlg.deleteLater()
        return
    if cmd == "cache_store":
        if self.confirm("Feche a Microsoft Store antes de continuar. Remover somente os arquivos de cache local da Store, sem abrir ou redefinir o aplicativo?"):
            self.dispatch(name, "", limpeza.cache_store)
        return
    if cmd == "registro":
        if self.iniciar_registro(name):
            self.dispatch(name, "registro", registro.analisar)
        return
    if cmd == "winsat":
        dlg = TelaDesempenho(self)
        dlg.exec()
        dlg.deleteLater()
        return
    if cmd == "explorer":
        if self.confirm("Reiniciar o Explorer? Salve o trabalho e interrompa operações de cópia antes de continuar. As janelas do Explorer poderão fechar."):
            self.dispatch(name, "", manutencao.explorer_reparar)
        return
    if cmd == "icones":
        self.dispatch(name, "", manutencao.atualizar_icones)
        return
    if cmd == "wifi":
        self.dispatch(name, "wifi-list", manutencao.wifi_lista)
        return
    if cmd == "programas":
        from gerenciar_apps import TelaProgramas
        dlg=TelaProgramas(self);dlg.exec();dlg.deleteLater()
        return
    if cmd == "uninstall":
        self.dispatch(name, "packages:uninstall", lambda: package_rows("list"))
        return
    if cmd == "residuos":
        self.dispatch(name, "residuos", residuos.analisar_detalhado)
        return
    if cmd == "midia":
        midia(self)
        return
    if cmd == "tor":
        from privacidade import abrir_tor
        abrir_tor(self)
        return
    if cmd == "winfr":
        recuperar(self)
        return
    if cmd == "limpeza_completa":
        dlg=limpeza.EscolherLimpeza(self)
        ok=dlg.exec();modo=dlg.modo;grupos=dlg.grupos();dlg.deleteLater()
        if not ok:return
        if modo=="arquivos" and grupos:
            self.dispatch(name,"previa_limpeza",lambda:limpeza.analisar(grupos))
        elif modo=="store" and self.confirm("Feche a Microsoft Store. Remover somente cache local, preservando configurações?","Iniciar"):
            self.dispatch(name,"",limpeza.cache_store)
        elif modo=="componentes":
            self.dispatch(name,"componentes",analisar_componentes)
        elif modo=="lixeira" and self.confirm("Excluir permanentemente o conteúdo da Lixeira de todas as unidades?","Excluir permanentemente"):
            self.dispatch(name,"",lambda:launch("$Clear-RecycleBin -Force"))
        return
    if cmd == "limpeza_seletiva":
        self.dispatch(name, "previa_limpeza", limpeza.analisar)
        return
    if cmd == "fila":
        self.selecionar_operacoes(name, "verificar",
            [("Diagnóstico", n, n, DICAS[n]) for n in VERIFICACOES])
        return
    if cmd == "qr":
        gerar_qr(self)
        return
    if cmd == "armazenamento":
        opcoes = {}
        for part in psutil.disk_partitions(all=False):
            try:
                u = psutil.disk_usage(part.mountpoint)
            except OSError:
                continue
            opcoes[f"{part.mountpoint} • {part.fstype} • {u.free/2**30:.1f} GiB livres de {u.total/2**30:.1f} GiB"] = part.mountpoint
        escolha, ok = QInputDialog.getItem(self, name, "Escolha uma unidade ou uma pasta específica:", [*opcoes, "Selecionar pasta específica…"], 0, False)
        if not ok:
            return
        pasta = opcoes.get(escolha) or QFileDialog.getExistingDirectory(self, "Escolha a pasta a analisar")
        if not pasta:
            return
        limite, ok = QInputDialog.getInt(self, name, "Arquivos grandes a partir de (MiB)", 100, 1, 1000000)
        if not ok:
            return
        escolha = QMessageBox.question(self, name,
            "Procurar também arquivos duplicados? A leitura pode demorar.",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
        if escolha == QMessageBox.Cancel:
            return
        cancelar = Event()
        self.dispatch(name, "pastas", lambda: analisar_pasta(
            pasta, limite * 1048576, escolha == QMessageBox.Yes, cancelar))
        self.progress.layout().addWidget(button("Cancelar análise", cancelar.set))
        return
    if cmd == "discos":
        exe = ferramentas_ext.obter(self, "smart", confirmar_execucao=True)
        # Cancelar a ferramenta opcional preserva o diagnóstico nativo.
        self.dispatch(name, "discos", lambda: smart.diagnostico(exe))
        return
    if cmd == "$Start-MpScan -ScanType QuickScan":
        if self.confirm("Iniciar a verificação rápida do Microsoft Defender?"):
            self.dispatch(name, "", verificar_defender)
        return
    if cmd == "diagnostico_rede":
        self.dispatch(name, "", diagnosticar_rede)
        return
    if cmd in ("integridade_windows","reparar_windows"):
        reparar=cmd=="reparar_windows"
        if reparar and not self.confirm("Reparar a imagem do Windows com DISM e, após sua conclusão, executar o SFC? Pode usar o Windows Update.","Iniciar reparação"):
            return
        self.dispatch(name,"sequencia",lambda: integridade_windows(reparar,self.andamento.emit))
        self.etapa.setText("Preparando operações…")
        self.etapas_ui=[]
        for title in (("Reparar imagem do Windows","Reparar arquivos protegidos") if reparar else ("Verificar imagem do Windows","Verificar arquivos protegidos")):
            line=label("○  "+title,"sub")
            self.etapas_ui.append((line,title))
            self.progress.layout().insertWidget(self.progress.layout().count()-2,line)
        return
    if cmd == "componentes":
        self.dispatch(name,"componentes",analisar_componentes)
        return
    if cmd == "reparar_disco":
        if self.confirm(f"Corrigir erros na unidade {DRIVE}? Salve seu trabalho. O Windows poderá solicitar o agendamento para a próxima reinicialização. A confirmação do agendamento será feita no console.","Reparar disco"):
            try:
                sp.Popen([str(SYS/"chkdsk.exe"),DRIVE,"/f"],cwd=SYS,creationflags=sp.CREATE_NEW_CONSOLE)
                self.complete(name,("Solicitado","Confira a janela do CHKDSK."))
            except OSError as exc:self.complete(name,exc)
        return
    if cmd == "recuperacao_windows":
        if self.confirm("Reiniciar agora nas opções avançadas do Windows? Salve todos os documentos e feche os aplicativos antes de continuar.","Reiniciar"):
            self.dispatch(name,"",lambda: launch("!shutdown.exe /r /o /t 0"))
        return
    if cmd == "advanced":
        self.dispatch(name, cmd, advanced)
        return
    if cmd == "hibernate":
        choice, ok = QInputDialog.getItem(
            self, name, "Hibernação", ["Ativar", "Desativar"], 0, False
        )
        if not ok or not self.confirm(
            choice + " a hibernação? Desativar também afeta a Inicialização Rápida."
        ):
            return
        cmd = "!powercfg.exe /h " + ("on" if choice == "Ativar" else "off")
    if cmd in ("list", "install", "upgrade", "search"):
        if cmd == "list":
            self.dispatch(name, "", lambda: package("list", ""))
            return
        term = ""
        if cmd in ("install", "search"):
            self.dispatch(name, "catalogo", lambda: package_rows("list"))
            return
        query = "upgrade" if cmd == "upgrade" else "search"
        self.dispatch(name, "packages:" + ("upgrade" if cmd == "upgrade" else "install"), lambda: package_rows(query, term.strip()))
        return
    if cmd in ("power", "info"):
        self.dispatch(
            name,
            cmd,
            {
                "power": lambda: run([SYS / "powercfg.exe", "/list"]),
                "info": inventory,
            }[cmd],
        )
        return
    if cmd in ("ping", "tracert"):
        host, ok = QInputDialog.getText(self, name, "Nome do host ou endereço IP")
        if not ok:
            return
        if not re.fullmatch(r"[A-Za-z0-9:][A-Za-z0-9.:-]{0,252}", host):
            QMessageBox.warning(self, "WinOptimus", "Endereço inválido.")
            return
        cmd = "!" + cmd + ".exe " + host
    if cmd == "shutdown":
        n, ok = QInputDialog.getInt(self, name, "Minutos até desligar", 30, 1, 1440)
        if not ok or not self.confirm(
            f"Desligar em {n} minutos? O Windows poderá fechar programas e perder trabalho não salvo."
        ):
            return
        cmd = f"!shutdown.exe /s /t {n*60}"
    if cmd in ("chip", "directx"):
        file = ferramentas_ext.obter(self, cmd, confirmar_execucao=True)
        if file is None:
            return
        folder = file.parent
        def external():
            sp.Popen([file], cwd=folder)
            return "Iniciado", str(file)

        self.dispatch(name, "", external)
        return
    warnings = {
        "restore": "Verificar novamente e reparar somente se a imagem for reparável? Pode usar Windows Update.",
        "Reparar SFC": "Verificar e reparar arquivos protegidos do Windows?",
        "Esvaziar lixeira": "Excluir permanentemente todo o conteúdo da Lixeira de todas as unidades?",
        "Ponto de restauração": "Solicitar um novo ponto? O Windows pode limitar a frequência. Confira a data retornada.",
        "Memória RAM": "Abrir o diagnóstico? Salve tudo antes de aceitar a reinicialização.",
        "Limpar cache DNS": "Limpar as entradas DNS armazenadas?",
        "Verificação rápida": "Iniciar a verificação rápida do Defender?",
        "Cancelar desligamento": "Cancelar o desligamento pendente?",
    }
    warning = warnings.get(cmd, warnings.get(name))
    if warning and not self.confirm(warning):
        return
    self.dispatch(name, "", lambda: launch(cmd))

# Marca a janela como ocupada e inicia o worker com progresso indeterminado.
def dispatch(self, name, mode, fn):
    if self.busy:
        raise RuntimeError("Uma manutenção já está em andamento.")
    self.busy = True
    self.status.hide()
    self.status.setText(name + " • Em andamento…")
    self.progress = QDialog(self)
    self.progress.setWindowModality(Qt.NonModal)
    self.progress.setWindowTitle(tr(name))
    self.atividade.show()
    layout = QVBoxLayout(self.progress)
    self.progress.setMinimumWidth(460)
    layout.setContentsMargins(20,18,20,18)
    layout.setSpacing(12)
    layout.addWidget(label(name,"heading"))
    description = label(DICAS.get(name, "Processando…"), "sub")
    description.setWordWrap(True)
    layout.addWidget(description)
    self.etapa = label("Executando operação…", "section")
    self.etapa.setWordWrap(True)
    layout.addWidget(self.etapa)
    indicator = QProgressBar()
    # Só mostramos avanço mensurável; uma barra indeterminada não finge percentual.
    indicator.setRange(0, 0)
    indicator.setTextVisible(False)
    indicator.setFixedHeight(9)
    layout.addWidget(indicator)
    rodape = QHBoxLayout()
    elapsed = label("Tempo decorrido: 00:00", "sub")
    rodape.addWidget(elapsed)
    rodape.addStretch()
    ocultar = button("Ocultar", self.progress.hide)
    ocultar.setFixedWidth(100)
    rodape.addWidget(ocultar)
    layout.addLayout(rodape)
    inicio = time.monotonic()
    timer = QTimer(self.progress)
    timer.timeout.connect(lambda: elapsed.setText("Tempo decorrido: " + time.strftime("%M:%S",time.gmtime(time.monotonic()-inicio))))
    timer.start(1000)
    self.progress.show()
    self.pending = (name, mode)
    self.worker(fn, self.handle)

# Interpreta o resultado na thread da interface; confirma etapas destrutivas antes de despachá-las.
def handle(self, r):
    name, mode = self.pending
    self.busy = False
    self.progress.close()
    self.progress.deleteLater()
    self.progress = None
    self.atividade.hide()
    self.status.setText("Pronto")
    if mode in ("wifi-list", "wifi-secret"):
        if isinstance(r, Exception):
            self.showtext(name, "Não foi possível consultar os perfis nesta conta.")
            return
        self.showtext(name, r)
        if mode == "wifi-list":
            perfil, ok = QInputDialog.getText(self, name, "Nome exato do perfil Wi-Fi:")
            if ok and perfil.strip() and self.confirm("Exibir a senha salva deste perfil nesta tela? Ela não será gravada no histórico."):
                self.dispatch(name, "wifi-secret", lambda: manutencao.wifi_perfil(perfil.strip()))
        return
    if mode == "componentes" and not isinstance(r,Exception):
        recomendado,raw=r
        if recomendado=="yes":
            self.complete(name,("Análise concluída","O DISM recomenda limpar componentes antigos."),detalhes=raw)
            if self.confirm("Remover componentes substituídos conforme recomendação do Windows? A operação pode demorar.","Iniciar limpeza"):
                self.dispatch(name,"",limpar_componentes)
        else:
            self.complete(name,("Sem necessidade" if recomendado=="no" else "Inconclusivo","Limpeza não iniciada."),detalhes=raw)
        return
    if mode == "registro" and not isinstance(r, Exception):
        entradas, total, falhas = r
        if not self.resumo_registro(name, len(entradas), total, falhas):
            return
        dlg = Seletor(self, f"{name} • {len(entradas)} de {total} referências", [
            (e.categoria, e.chave.rsplit("\\",1)[-1]+" "+e.nome, str(i), e.chave+" • "+e.valor)
            for i,e in enumerate(entradas)], pacotes=True, remoto=False)
        itens = [entradas[int(i)] for i in dlg.selecionados()] if dlg.exec() else []
        dlg.deleteLater()
        if itens and self.confirm("Excluir permanentemente as referências selecionadas? Sem backup.\n\n" + "\n".join(e.chave+" "+e.nome for e in itens)):
            self.dispatch(name, "", lambda: registro.corrigir(itens))
        return
    if mode == "residuos" and not isinstance(r, Exception):
        itens, evidencias, *tamanhos = r
        dlg=residuos.PreviaResiduos(self,itens,evidencias,tamanhos[0] if tamanhos else None)
        escolhidos=dlg.selecionados() if dlg.exec() else []
        identidades=dlg.identidades
        dlg.deleteLater()
        if escolhidos and self.confirm("Mover as pastas selecionadas para a Lixeira? Revise se contêm dados que deseja manter.\n\n"+"\n".join(str(p) for _,p in escolhidos)):
            self.dispatch(name, "", lambda: residuos.remover(escolhidos,identidades))
        return
    if mode == "discos" and not isinstance(r, Exception):
        nativos, detalhes_smart = r
        if not nativos and not detalhes_smart:
            self.showtext(name, "Nenhum disco identificado.")
        else:
            self.mostrar_cartoes(name, detalhes_smart + nativos)
        return
    if mode == "programas" and not isinstance(r, Exception):
        if not r:
            self.showtext(name, "Nenhum programa registrado encontrado.")
            return
        dlg = Seletor(self, name, manutencao.registros_programas(r), remoto=False, app_icons=True)
        dlg.abrir.setText("Abrir desinstalador do Windows")
        if dlg.exec():
            self.complete(name, launch("appwiz.cpl"))
        dlg.deleteLater()
        return
    if mode == "catalogo":
        self.catalogo(name, [] if isinstance(r, Exception) else r)
        return
    if mode == "previa_limpeza":
        if isinstance(r, Exception):
            self.showtext(name, "Não foi possível consultar o perfil local. Nenhum arquivo foi alterado.")
            return
        arquivos, falhas = r
        dlg = limpeza.Previa(self, arquivos, falhas)
        itens = dlg.selecionados() if dlg.exec() else []
        dlg.deleteLater()
        if itens:
            total = limpeza.tamanho(sum(a.tamanho for a in itens))
            if self.confirm(f"Excluir permanentemente {len(itens)} arquivo(s) ({total}) sem passar pela Lixeira?"
                            + "\n\n" + "\n".join(str(a.caminho) for a in itens), acao="Excluir permanentemente"):
                self.dispatch(name, "limpeza_final", lambda: limpeza.limpar(itens))
        return
    if mode == "limpeza_final" and isinstance(r, Exception):
        r = RuntimeError("Limpeza interrompida. Repita a análise para conferir o estado dos arquivos.")
    if isinstance(r, Exception):
        self.complete(name, r)
        return
    if mode == "sequencia":
        estado, texto = r
        resumo, _, detalhes = texto.partition("\n\nDISM:")
        self.complete(name, (estado, resumo), detalhes=("DISM:"+detalhes) if detalhes else None)
        return
    if mode == "fila":
        estado, texto = r
        resumo = texto.split("\n\n", 1)[0]
        self.complete(name, (estado, resumo), detalhes=texto, registrar_detalhes=False)
        if name == "Desinstalar com WinGet" and self.confirm("Analisar os resíduos dos aplicativos desinstalados?"):
            self.dispatch(name, "residuos", residuos.analisar_detalhado)
        return
    if mode == "pastas":
        self.showtext(name, r, export=True)
        return
    if mode == "info":
        self.got_hw(r)
        self.details(r)
        return
    if mode.startswith("packages:"):
        if not r:
            self.showtext(name, "Nenhum pacote selecionável encontrado. Tente outro nome ou confira o WinGet.")
            return
        registros = [("WinGet", f[0] + "  •  " + f[2] + (" → " + f[3] if mode == "packages:upgrade" and len(f)>3 else ""), f[1], "Identificador: " + f[1] + "\n" + " • ".join(f[2:])) for f in r]
        self.selecionar_operacoes(name, mode.split(":")[1], registros)
        return
    if mode == "power":
        items = plans(r)
        if not items:
            self.complete(name, RuntimeError("Não foi possível listar os planos."))
            return
        options = [n + (" • ativo" if a else "") for g, n, a in items]
        current = next((i for i, x in enumerate(items) if x[2]), 0)
        dlg = QDialog(self)
        dlg.setWindowTitle(tr(name))
        layout = QVBoxLayout(dlg)
        combo = QComboBox()
        combo.addItems(options)
        combo.setCurrentIndex(current)
        layout.addWidget(combo)
        layout.addWidget(
            button(
                "Ajustes avançados", lambda: launch("control.exe powercfg.cpl,,1")
            )
        )
        layout.addWidget(button("Aplicar", dlg.accept, style="blue"))
        layout.addWidget(button("Cancelar", dlg.reject))
        if dlg.exec():
            guid, title, _ = items[combo.currentIndex()]
            self.dispatch(name, "", lambda: activate(guid, title))
        return
    if mode == "advanced":
        items = [
            x
            for x in r
            if x.get("value")
            and (
                any(x["choices"])
                or (x.get("min") is not None and x.get("max") is not None)
            )
        ]
        if not items:
            self.showtext(
                name, "O driver não informou opções compatíveis para edição."
            )
            return
        options = [f"{x['adapter']} • {x['label']} ({x['value']})" for x in items]
        opt, ok = QInputDialog.getItem(
            self, name, "Adaptador e configuração atual", options, 0, False
        )
        if not ok:
            return
        item = items[options.index(opt)]
        choices = [v for v in item["choices"] if v]
        if choices:
            value, ok = QInputDialog.getItem(
                self,
                name,
                item["label"],
                choices,
                choices.index(item["value"]) if item["value"] in choices else 0,
                False,
            )
        else:
            low, high, step = (
                int(item["min"]),
                int(item["max"]),
                int(item["step"] or 1),
            )
            value, ok = QInputDialog.getInt(
                self, name, item["label"], int(item["value"]), low, high, step
            )
            if (value - low) % step:
                self.showtext(name, "Incremento inválido.")
                return
            value = str(value)
        if (
            ok
            and value != str(item["value"])
            and self.confirm(
                opt
                + " → "
                + value
                + "? O adaptador pode reiniciar e desconectar a rede."
            )
        ):
            self.dispatch(name, "", lambda: change_net(item, value))
        return
    self.complete(name, r)
