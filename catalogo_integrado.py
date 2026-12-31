"""Integra o catálogo paginado ao instalador existente, sem tocar na fila."""
from datetime import datetime
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QHBoxLayout, QPushButton, QProgressBar
from selecao import Seletor, CATALOGO, CATALOGO_EXTRA
from catalogo_winget import Modelo, consultar


class CatalogoIntegrado(Seletor):
    def __init__(self, painel):
        principais = [(g,n,k,k) for g,apps in CATALOGO.items() for n,k in apps.items()]
        extras = [(g,n,k,k) for g,apps in CATALOGO_EXTRA.items() for n,k in apps.items()]
        super().__init__(painel,"Instalar aplicativos",principais,pacotes=True,mais=extras)
        self.painel_programas = painel
        self.setWindowFlags(Qt.Widget)
        self.curados = tuple(principais + extras)
        self.mais = []
        self.modelo = Modelo(self.curados)
        self.ids_escolhidos = {}
        self.instalados = set()
        self.numero = 0
        self.carregando = False
        self.expandido = False
        self.paginado = True
        self.busca.setPlaceholderText("Filtrar por nome ou ID…")
        layout = self.layout()
        rodape = layout.itemAt(layout.count()-1).layout()
        rodape.removeWidget(self.vermais)
        self.vermais.clicked.disconnect(self.adicionar_mais)
        self.vermais.setText("Próxima")
        self.vermais.clicked.connect(lambda: self.mudar_pagina(1))
        self.vermais.show()
        self.anterior = QPushButton("Anterior")
        self.anterior.clicked.connect(lambda: self.mudar_pagina(-1))
        nav = QHBoxLayout()
        layout.removeWidget(self.contagem)
        nav.addWidget(self.contagem,1)
        nav.addWidget(self.anterior)
        nav.addWidget(self.vermais)
        layout.insertLayout(layout.count()-1,nav)
        topo = QHBoxLayout()
        self.ampliar_btn = QPushButton("Catálogo completo")
        self.ampliar_btn.setObjectName("blue")
        self.ampliar_btn.clicked.connect(self.carregar)
        self.info = QLabel("Catálogo recomendado disponível.")
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        topo.addWidget(self.ampliar_btn)
        topo.addWidget(self.info,1)
        layout.insertLayout(2,topo)
        self.progresso = QProgressBar()
        self.progresso.setRange(0,0)
        self.progresso.setTextVisible(False)
        self.progresso.hide()
        layout.insertWidget(3,self.progresso)
        for b in (self.anterior,self.ampliar_btn):
            b.setAutoDefault(False)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(180)
        self.debounce.timeout.connect(self.aplicar_filtro)
        self.aplicar_filtro()

    def selecionados(self):
        if not getattr(self,"paginado",False):
            return super().selecionados()
        return list(self.ids_escolhidos.values())

    def filtrar(self,*args):
        if not getattr(self,"paginado",False):
            return super().filtrar()
        self.debounce.start()

    def aplicar_filtro(self):
        self.filtrados = self.modelo.filtrar(self.busca.text(),self.grupo.currentData())
        self.numero = 0
        self.renderizar()

    def mudar_pagina(self, delta):
        if self.debounce.isActive():
            self.debounce.stop()
            self.aplicar_filtro()
        self.numero += delta
        self.renderizar()

    def renderizar(self):
        rows,self.numero,self.paginas = self.modelo.pagina(self.filtrados,self.numero)
        self.lista.blockSignals(True)
        self.lista.setUpdatesEnabled(False)
        try:
            # Respostas de favicon pendentes não podem acessar itens já destruídos.
            for itens in self.ico_pendentes.values():
                itens.clear()
            self.ico_solicitados.clear()
            self.lista.clear()
            self.adicionar([(g,n+("  •  Instalado" if k.casefold() in self.instalados else ""),k,d)
                            for g,n,k,d in rows])
            for item in self.itens():
                g,n,k,d = item.data(Qt.UserRole)
                item.setText(n+"   •   "+g)
                item.setCheckState(Qt.Checked if k.casefold() in self.ids_escolhidos else Qt.Unchecked)
            self.lista.setCurrentRow(0 if rows else -1)
            self.lista.scrollToTop()
        finally:
            self.lista.blockSignals(False)
            self.lista.setUpdatesEnabled(True)
        self.anterior.setEnabled(self.numero>0)
        self.vermais.setEnabled(self.numero+1<self.paginas)
        self.atualizar()
        self.ico_timer.start()

    def atualizar(self,*args):
        if not getattr(self,"paginado",False):
            return super().atualizar()
        for item in self.itens():
            k = item.data(Qt.UserRole)[2]
            if item.checkState()==Qt.Checked:
                self.ids_escolhidos[k.casefold()] = k
            else:
                self.ids_escolhidos.pop(k.casefold(),None)
        super().atualizar()
        total = f"{len(self.filtrados):,}".replace(",",".")
        self.contagem.setText(f"{total} resultados • Página {self.numero+1}/{self.paginas} • {len(self.ids_escolhidos)} selecionado(s)")
        if self.carregando:
            self.abrir.setEnabled(False)
            self.extra.setEnabled(False)

    def desmarcar(self):
        if getattr(self,"paginado",False):
            self.ids_escolhidos.clear()
        super().desmarcar()

    def marcar_instalados(self, rows):
        if isinstance(rows,Exception):
            self.detalhe.setToolTip("Inventário indisponível.")
            return
        self.instalados = {r[1].casefold() for r in rows if len(r)>1}
        self.renderizar()

    def carregar(self):
        p = self.painel_programas
        if self.carregando:
            return
        if p.ocupado():
            self.info.setText("Aguarde a operação atual terminar.")
            return
        from sistema import DATA, package
        self.carregando = True
        self.ampliar_btn.setEnabled(False)
        self.progresso.show()
        self.info.setText("Consultando catálogo WinGet…")
        self.atualizar()
        forcar = self.expandido
        curados = self.curados
        def trabalho():
            r = consultar(DATA/"catalogo-winget.json",lambda: package("search","",timeout=90)[1],forcar)
            return Modelo(curados,r.registros),r
        p.owner.worker(trabalho,self.receber_catalogo)

    def receber_catalogo(self, resultado):
        self.carregando = False
        self.ampliar_btn.setEnabled(True)
        self.progresso.hide()
        if isinstance(resultado,Exception):
            self.info.setText("Consulta indisponível. O catálogo anterior continua disponível.")
            self.atualizar()
            return
        self.modelo,r = resultado
        antes = len(self.ids_escolhidos)
        self.ids_escolhidos = {k:self.modelo.ids[k] for k in self.ids_escolhidos if k in self.modelo.ids}
        perdidos = antes-len(self.ids_escolhidos)
        self.expandido = True
        self.ampliar_btn.setText("Atualizar catálogo")
        if self.grupo.findData("Outros (WinGet)")<0:
            self.grupo.addItem("Outros (WinGet)","Outros (WinGet)")
        total = f"{len(r.registros):,}".replace(",",".")
        self.info.setText(f"{total} pacotes WinGet • {r.origem} • {datetime.fromtimestamp(r.data):%d/%m %H:%M}"
                          + (f" • {r.descartados} linhas ignoradas" if r.descartados else "")
                          + (f" • {perdidos} seleções indisponíveis" if perdidos else "")
                          + (" • "+r.aviso if r.aviso else ""))
        self.debounce.stop()
        self.aplicar_filtro()

    def accept(self):
        p = self.painel_programas
        if p.ocupado() or self.carregando:
            self.consulta = ""
            return
        term = self.consulta
        self.consulta = ""
        if term:
            from sistema import package_rows
            p.owner.dispatch("Instalar aplicativos","packages:install",lambda:package_rows("search",term,timeout=60))
        elif self.selecionados():
            p.owner.revisar_fila("Instalar aplicativos","install",self.selecionados())

    def reject(self):
        self.desmarcar()
