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
from componentes import button, label, painel, barra_progresso
from tema import estado_visual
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
    instalados = {r[1].casefold() for r in (rows or [])}
    registros = []
    for grupo, apps in CATALOGO.items():
        for titulo, ident in apps.items():
            suffix = "  •  Instalado" if ident.casefold() in instalados else ""
            registros.append((grupo, titulo + suffix, ident, ident))
    extras=[(grupo,titulo+("  •  Instalado" if ident.casefold() in instalados else ""),ident,ident)
            for grupo,apps in CATALOGO_EXTRA.items() for titulo,ident in apps.items()]
    dlg = Seletor(self, "Instalar aplicativos", registros, pacotes=True, mais=extras)
    if rows is None:
        # O catálogo local aparece imediatamente; o inventário é complementar.
        self.worker(lambda:package_rows("list",timeout=60), dlg.marcar_instalados)
    if dlg.exec():
        term = dlg.consulta
        ids = dlg.selecionados()
        if term:
            self.dispatch(name, "packages:install", lambda: package_rows("search", term, timeout=60))
        elif ids:
            self.revisar_fila(name, "install", ids)
    dlg.deleteLater()

# Atualiza o indicador de progresso com a etapa real da fila.
def mostrar_etapa(self, indice, total, nome):
    if not self.busy or self.pending[1] not in ("fila","sequencia","limpeza_lote","directx"):
        return
    barra = self.progress.findChild(QProgressBar)
    barra.setRange(0, total)
    barra.setValue(indice)
    if self.pending[1]=="limpeza_lote":
        texto=nome+(f" · {indice*100//total}%" if total else "")
        self.etapa.setText(texto);self.status.setText(texto);return
    barra.setTextVisible(False)
    self.etapa.setText(f"Etapa {indice+1} de {total} • {nome} ({indice} concluída(s))")
    if self.pending[1]=="sequencia":
        self.indice_etapa=indice
        self.progresso_etapa.setRange(0,0);self.progresso_etapa.setTextVisible(False)
        for k,(line,title) in enumerate(self.etapas_ui):
            prefix="✓" if k<indice else "●" if k==indice else "○"
            line.setText(prefix+"  "+title)
            estado_visual(line,"sucesso" if k<indice else "info" if k==indice else "neutro")
    self.status.setText(f"Etapa {indice+1} de {total} • {nome[:40]}")
    if indice + 1 == total and self.pending[1]=="fila":
        self.parar.setEnabled(False)

def mostrar_percentual(self,etapa,valor):
    """Percentual emitido pelo comando atual, nunca uma estimativa artificial."""
    if not self.busy or self.pending[1]!="sequencia" or getattr(self,"indice_etapa",-1)!=etapa:return
    self.progresso_etapa.setRange(0,100);self.progresso_etapa.setValue(valor)
    self.progresso_etapa.setTextVisible(True)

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
    if modo=="verificar":
        from selecao_manutencao import TelaManutencao
        dlg=TelaManutencao(self,registros)
    else:
        dlg=Seletor(self,name,registros,pacotes=True,remoto=False,app_icons=True)
    if dlg.exec():
        self.revisar_fila(name, modo, dlg.selecionados())
    dlg.deleteLater()

# Encaminha cada ação pela regra correspondente e mantém as confirmações de segurança.
def start(self, name):
    if name=="Informações do sistema":name="Hardware"  # atalho legado/favoritos
    # Atalhos persistidos de versões antigas podem apontar para ações retiradas.
    if name not in ACTIONS:return
    cmd = ACTIONS[name]
    if cmd=="protecao_auditoria":
        self.go("protecao")
        if self.live:self.painel_protecao.analisar_agora()
        return
    painel_apps=getattr(self,"painel_programas",None)
    if painel_apps and self.live and name in ("Gerenciar aplicativos","Instalar aplicativos","Aplicativos nativos"):
        self.go("programas");painel_apps.mostrar_aba(name);return
    if painel_apps and (painel_apps.job or getattr(painel_apps.nativos_ui,"job",None)):
        self.status.setText("Aguarde a operação em Programas.");self.status.show();return
    if getattr(getattr(self,"painel_rede",None),"ativo",False):
        from catalogo_acoes import GRUPO_ACAO
        if GRUPO_ACAO.get(name)=="rede":
            self.status.setText("Aguarde a operação de rede atual.");self.status.show();return
    # Uma gravação curta de preferências não pode concorrer com outro ajuste do Windows.
    if getattr(getattr(self,"painel_otimizacoes",None),"escrita",False) and cmd not in ("qr","buscar_arquivos","info","arquivos_bloqueados"):
        self.status.setText("Aguarde a aplicação dos ajustes do Windows.");self.status.show()
        return
    # Novas ferramentas são diálogos próprios: abrir não executa nenhuma alteração.
    if cmd in ("conversor","renomear_lote","rede_local","testar_perifericos"):
        if cmd=="testar_perifericos":
            from teste_perifericos import TelaPerifericos
            cls=TelaPerifericos
        else:
            from telas_utilitarios import TelaConversor,TelaRenomear,TelaRedeLocal
            cls={"conversor":TelaConversor,"renomear_lote":TelaRenomear,"rede_local":TelaRedeLocal}[cmd]
        dlg=cls(self);dlg.exec();dlg.deleteLater();return
    from integradas import CONSULTAS, TelaIntegrada
    if name=="Inicialização":
        if self.busy:
            self.status.setText("Aguarde a manutenção para alterar a inicialização.")
            return
        from inicializacao import TelaInicializacao
        dlg=TelaInicializacao(self);dlg.exec();dlg.deleteLater()
        return
    if name=="Dispositivos":
        from dispositivos import TelaDispositivos
        dlg=TelaDispositivos(self);dlg.exec();dlg.deleteLater();return
    if name=="Som":
        from tela_som import TelaSom
        dlg=TelaSom(self);dlg.exec();dlg.deleteLater();return
    if name in ("Adaptadores de rede","Informações de rede"):
        from paineis_consulta import TelaConsultaVisual
        dlg=TelaConsultaVisual(self,name);dlg.exec();dlg.deleteLater()
        return
    if name in CONSULTAS:
        # Consultas são independentes; o painel bloqueia suas alterações enquanto
        # uma manutenção principal está ativa (inclusive os atalhos avançados).
        dlg = TelaIntegrada(self, name)
        dlg.exec()
        dlg.deleteLater()
        return
    # Abrir um cartão nunca inicia uma alteração. Consultas e ferramentas locais
    # que já têm sua própria interface também ficam acessíveis durante manutenção.
    independentes = {"qr", "buscar_arquivos", "info", "arquivos_bloqueados", "discos"}
    if self.busy and (cmd not in independentes or (cmd == "info" and not self.hw)):
        # A fila guarda intenções, não autorizações: cada ação é revista quando chegar sua vez.
        if self.confirm("Há uma manutenção em andamento. Adicionar "+name+" à fila? A ação ainda exigirá sua confirmação.","Adicionar à fila"):
            self.fila_espera.append(name);self.atualizar_fila()
            if not self.busy:QTimer.singleShot(0,self.avancar_fila)
        return
    if cmd in ("energia_painel","jogos_painel","interface_painel"):
        # Abrir o grupo apenas apresenta opções; cada ação conserva a própria confirmação.
        dlg=QDialog(self);dlg.setWindowTitle(name);dlg.resize(520,300)
        l=QVBoxLayout(dlg);painel(l,name,"Escolha uma opção para consultar ou ajustar.","game" if cmd=="jogos_painel" else "power" if cmd=="energia_painel" else "repair")
        opcoes={"energia_painel":("Planos, tela e suspensão","Hibernação","Diagnóstico energético"),
                "jogos_painel":("Modo de Jogo","Xbox Game Bar","Gráficos e HAGS"),
                "interface_painel":("Reparar barra de tarefas","Atualizar ícones")}[cmd]
        if cmd=="jogos_painel":
            aviso=label("Estes controles avançados permanecem nas configurações oficiais do Windows.","sub");aviso.setWordWrap(True);l.addWidget(aviso)
        escolhido=[]
        def escolher(n):
            escolhido.append(n);dlg.accept()
        for n in opcoes:l.addWidget(button(n,lambda nome=n:escolher(nome)))
        l.addStretch();l.addWidget(button("Fechar",dlg.reject));ok=dlg.exec();dlg.deleteLater()
        if ok and escolhido:
            if escolhido[0]=="Planos, tela e suspensão":
                from energia import consultar
                self.dispatch(name,"energia_config",consultar)
            else:self.start(escolhido[0])
        return
    # Apenas ações sem revisão própria precisam de autorização aqui. Abrir
    # interfaces, consultar dados e selecionar alvos não altera o Windows.
    revisao_propria = {"politicas","privacidade_windows","apps_nativos","winsat",
        "fila","registro","programas","limpeza_completa","main.cpl","install",
        "search","upgrade","list","uninstall","residuos","wifi","midia","tor",
        "winfr","limpeza_seletiva","armazenamento","discos","componentes","diagnostico_rede",
        "power","advanced","hibernate","shutdown","directx","chip","cache_store",
        "explorer","mdsched.exe","reparar_windows","reparar_disco","recuperacao_windows",
        "$Start-MpScan -ScanType QuickScan","ping","tracert","backup","restore",
        "!ipconfig.exe /flushdns","!shutdown.exe /a","$Clear-RecycleBin -Force"}
    abertura = (cmd.startswith(("ms-settings:","windowsdefender:"))
        or cmd in ("temp","wtemp","prefetch","tools","root","data")
        or (cmd.lower().endswith((".msc",".cpl",".exe")) and
            not cmd.startswith(("!","$")) and cmd!="mdsched.exe")
        or cmd=="perfmon.exe /rel")
    if cmd not in independentes | revisao_propria and not abertura:
        if not self.confirm(DICAS.get(name,name), "Iniciar"):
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
        self.dispatch(name, "packages:uninstall", lambda: package_rows("list",timeout=60))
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
        ok=dlg.exec();grupos=dlg.grupos();extras=dlg.extras();dlg.deleteLater()
        if ok and (grupos or extras):
            self.dispatch(name,"limpeza_lote",lambda:limpeza.limpar_categorias(grupos,extras,self.andamento.emit))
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
        from armazenamento import TelaArmazenamento
        dlg=TelaArmazenamento(self)
        ok=dlg.exec();pasta,limite,duplicados=dlg.selecao();dlg.deleteLater()
        if not ok or not pasta:return
        cancelar = Event()
        self.dispatch(name, "pastas", lambda: analisar_pasta(
            pasta, limite * 1048576, duplicados, cancelar, estruturado=True))
        self.progress.layout().addWidget(button("Cancelar análise", cancelar.set))
        return
    if cmd == "discos":
        from armazenamento import TelaSaudeDiscos
        dlg=TelaSaudeDiscos(self);dlg.exec();dlg.deleteLater()
        return
    if cmd == "$Start-MpScan -ScanType QuickScan":
        if self.confirm("Iniciar a verificação rápida do Microsoft Defender?"):
            self.dispatch(name, "", verificar_defender)
        return
    if cmd == "diagnostico_rede":
        self.go("rede");self.rede_tabs.setCurrentIndex(0);self.painel_rede.consultar()
        return
    if cmd in ("integridade_windows","reparar_windows"):
        reparar=cmd=="reparar_windows"
        if reparar and not self.confirm("Reparar a imagem do Windows com DISM e, após sua conclusão, executar o SFC? Pode usar o Windows Update.","Iniciar reparação"):
            return
        self.dispatch(name,"sequencia",lambda: integridade_windows(reparar,self.andamento.emit,self.percentual.emit))
        self.etapa.setText("Preparando operações…")
        self.etapas_ui=[]
        self.indice_etapa=-1
        self.progresso_etapa=barra_progresso(19,indeterminado=True,texto=False)
        self.progress.layout().insertWidget(self.progress.layout().count()-1,self.progresso_etapa)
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
            self.catalogo(name, None)
            return
        query = "upgrade" if cmd == "upgrade" else "search"
        self.dispatch(name, "packages:" + ("upgrade" if cmd == "upgrade" else "install"), lambda: package_rows(query, term.strip(),timeout=60))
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
    if cmd == "directx":
        from tela_directx import TelaDirectX
        dlg=TelaDirectX(self);dlg.exec();dlg.deleteLater()
        return
    if cmd == "chip":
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
    self.atualizar_fila()
    layout = QVBoxLayout(self.progress)
    self.progress.setMinimumWidth(460)
    layout.setContentsMargins(20,18,20,18)
    layout.setSpacing(12)
    painel(layout,name,DICAS.get(name,"Processando…"),"activity")
    self.etapa = label("Executando operação…", "section")
    self.etapa.setWordWrap(True)
    layout.addWidget(self.etapa)
    # Só mostramos avanço mensurável; uma barra indeterminada não finge percentual.
    indicator = barra_progresso(16,indeterminado=True,texto=False)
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
    timer.timeout.connect(lambda: elapsed.setText("Tempo decorrido: " + time.strftime("%H:%M:%S",time.gmtime(time.monotonic()-inicio))))
    timer.start(1000)
    self.progress.show()
    self.pending = (name, mode)
    if mode=="reversao":
        # Evita escolhas durante a restauração que seriam perdidas na releitura.
        self.painel_otimizacoes.setEnabled(False)
    self.worker(fn, self.handle)

# Interpreta o resultado na thread da interface; confirma etapas destrutivas antes de despachá-las.
def handle(self,r):
    """Finaliza e só libera a fila após fechar eventuais revisões de resultado."""
    try:
        _handle(self,r)
    finally:
        self.atualizar_fila()
        if not self.busy and self.fila_espera:
            QTimer.singleShot(0,self.avancar_fila)

def _handle(self, r):
    name, mode = self.pending
    self.busy = False
    self.progress.close()
    self.progress.deleteLater()
    self.progress = None
    self.atividade.hide()
    self.status.setText("Pronto")
    if mode=="reversao":
        # Invalida a consulta dos ajustes: a próxima abertura lê os valores efetivos.
        p=self.painel_otimizacoes;p.iniciado=False;p.estado={};p.repor();p.setEnabled(True)
        if self.pagina_atual=="otimizacao":p.carregar()
        self.painel_reversao.carregar()
        self.complete(name,r,registrar_detalhes=False)
        return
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
        if itens and self.confirm("Remover as referências selecionadas após salvar backup do Registro?\n\n" + "\n".join(e.chave+" "+e.nome for e in itens)):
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
    if mode=="limpeza_lote" and not isinstance(r,Exception):
        estado,saida=r;resumo,_,detalhes=saida.partition("\n\n")
        self.complete(name,(estado,resumo),detalhes=detalhes)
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
        if isinstance(r,dict):
            from armazenamento import TelaResultadoArmazenamento
            dlg=TelaResultadoArmazenamento(self,r);dlg.exec();dlg.deleteLater()
        else:self.showtext(name, r, export=True)
        return
    if mode == "info":
        self.got_hw(r)
        self.details(r)
        return
    if mode.startswith("packages:"):
        # Não oferecer IDs ambíguos de uma saída tabular do WinGet.
        from gerenciar_apps import identidades_win_get
        r=list(identidades_win_get(r).values())
        if not r:
            self.showtext(name, "Nenhum pacote selecionável encontrado. Tente outro nome ou confira o WinGet.")
            return
        registros = [("WinGet", f[0] + "  •  " + f[2] + (" → " + f[3] if mode == "packages:upgrade" and len(f)>3 else ""), f[1], "Identificador: " + f[1] + "\n" + " • ".join(f[2:])) for f in r]
        self.selecionar_operacoes(name, mode.split(":")[1], registros)
        return
    if mode=="energia_config":
        from energia import escolher,aplicar
        escolhido=escolher(self,r)
        if escolhido and self.confirm("Aplicar somente as alterações selecionadas ao plano de energia?","Aplicar"):
            self.dispatch(name,"",lambda:aplicar(*escolhido))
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


def atualizar_fila(self):
    """Mostra a fila sem misturar operações em curso com as aguardando autorização."""
    n=len(self.fila_espera)
    self.atividade.setVisible(self.busy or bool(n))
    self.atividade.setText(("Operação em andamento" if self.busy else "Fila de operações")+f" • {n} aguardando")

def avancar_fila(self):
    """Inicia somente a próxima revisão; se cancelada, passa à seguinte."""
    if self.busy or not self.fila_espera or not self.isEnabled():return
    from PySide6.QtWidgets import QApplication
    if QApplication.activeModalWidget():
        QTimer.singleShot(500,self.avancar_fila);return
    nome=self.fila_espera.pop(0);self.atualizar_fila()
    self.start(nome)
    if not self.busy and self.fila_espera:QTimer.singleShot(0,self.avancar_fila)

def ver_fila(self):
    """Permite ver o progresso e descartar pedidos ainda não iniciados."""
    from PySide6.QtWidgets import QListWidget
    dlg=QDialog(self);dlg.setWindowTitle("Central de operações");dlg.resize(570,360)
    l=QVBoxLayout(dlg);l.addWidget(label("Central de operações","heading"))
    ativo=label(self.pending[0] if self.busy else "Nenhuma manutenção ativa","section");l.addWidget(ativo)
    lista=QListWidget();l.addWidget(lista,1)
    def carregar():
        ativo.setText(self.pending[0] if self.busy else "Nenhuma manutenção ativa")
        atual=[lista.item(i).text() for i in range(lista.count())]
        if atual!=self.fila_espera:
            lista.clear();lista.addItems(self.fila_espera)
    def cancelar():
        i=lista.currentRow()
        if 0<=i<len(self.fila_espera) and lista.item(i).text()==self.fila_espera[i]:
            self.fila_espera.pop(i);self.atualizar_fila();carregar()
    def progresso():
        dlg.accept()
        if self.progress:self.progress.show();self.progress.raise_()
    row=QHBoxLayout();l.addLayout(row);row.addWidget(button("Ver progresso",progresso))
    row.addWidget(button("Remover da fila",cancelar));row.addStretch();row.addWidget(button("Fechar",dlg.reject))
    timer=QTimer(dlg);timer.timeout.connect(carregar);timer.start(500);carregar();dlg.exec();dlg.deleteLater()
