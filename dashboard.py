"""Painel inicial compacto, telemetria e análise explícita sem alterações."""
import datetime
import time
import math
import psutil
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QBoxLayout,QFrame,QGridLayout,QHBoxLayout,
    QSizePolicy,QVBoxLayout)
from componentes import Curve,IconeLabel,box,label,button,DescricaoCartao,RotuloElidido
from catalogo_acoes import NOMES,ICONES
from idioma import tr
from sistema import DATA,gpu
from painel_analise import montar_analise
from ilustracoes import BannerIntegrado
import analise_rapida

# A descrição de cada categoria informa o que o painel existente contém.
CATEGORIAS = (
    ("manutencao","Limpeza e registro"),
    ("otimizacao","Desempenho, inicialização e energia"),
    ("diagnostico","Integridade, segurança e reparo"),
    ("programas","Instalar, atualizar e desinstalar"),
    ("sistema","Hardware e administração"),
    ("rede","Conexões, rotas e diagnóstico"),
    ("armazenamento","Espaço, saúde e discos"),
    ("ferramentas","Utilitários e compatibilidade"),
)
ATALHOS = (
    ("Limpeza","clean","Limpeza completa",None),
    ("Otimizar","activity",None,"otimizacao"),
    ("Reparar","repair",None,"diagnostico"),
    ("Programas","package",None,"programas"),
    ("Hardware","cpu",None,"sistema"),
    ("Rede","network",None,"rede"),
    ("Teclado e mouse","mouse","Testar teclado e mouse",None),
    ("Ferramentas","repair",None,"ferramentas"),
)


def _cartao_atalho(self,titulo,icone,acao,pagina,descricao=None,acento="azul"):
    """Atalho visual; ações usam o mesmo despachante e páginas a mesma navegação."""
    def navegar():
        """Leva o usuário à área correspondente, sem executar ferramentas."""
        if pagina=="sistema":self.sistema_tabs.setCurrentIndex(0)
        if pagina=="rede":self.rede_tabs.setCurrentIndex(0)
        self.go(pagina)
    b=self.action(acao) if acao else button(titulo,navegar)
    b.setText("");b.setObjectName("action");b.setProperty("acentoInicio",acento)
    b.setAccessibleName(tr(titulo))
    b.setMinimumWidth(0);b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    b.setFixedHeight(56 if descricao is not None else 62)
    l=QHBoxLayout(b) if descricao is not None else QVBoxLayout(b)
    l.setContentsMargins(7,4,7,4);l.setSpacing(3)
    ic=IconeLabel(icone,25 if descricao is not None else 30,"actionIcon",32 if descricao is not None else 40,acento=acento)
    if descricao is None:l.addStretch()
    l.addWidget(ic,0,Qt.AlignVCenter if descricao is not None else Qt.AlignHCenter)
    nome=label(titulo,"actionTitle");nome.setWordWrap(True)
    nome.setAlignment(Qt.AlignLeft|Qt.AlignVCenter if descricao is not None else Qt.AlignCenter)
    nome.setMinimumWidth(0)
    if descricao is not None:
        col=QVBoxLayout();col.setSpacing(0);col.addWidget(nome)
        texto=DescricaoCartao(descricao);texto.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);col.addWidget(texto)
        texto.setAttribute(Qt.WA_TransparentForMouseEvents);l.addLayout(col,1)
        b.setToolTip(tr(descricao))
    else:
        # Reserve duas linhas completas: o tamanho fixo de 62 px cortava o título.
        l.addWidget(nome);l.addStretch()
        b.titulo_atalho=nome;b.icone_atalho=ic
        b.setToolTip(tr(titulo))
    for w in (ic,nome):w.setAttribute(Qt.WA_TransparentForMouseEvents)
    return b


def dashboard(self,l):
    """Monta o novo painel; a análise só inicia ao pressionar o botão."""
    l.parentWidget().setProperty("visualInicio",True)
    self.analise_ativa=False
    self.analise_cache=DATA/"analise_rapida.json"
    self.analise_resultado=analise_rapida.ler_cache(self.analise_cache)
    self.volumes=[]
    # Telemetria leve permanece independente da análise.
    self.banner_inicio=BannerIntegrado();self.banner_inicio.setObjectName("card");l.addWidget(self.banner_inicio)
    welcome=QHBoxLayout(self.banner_inicio);welcome.setContentsMargins(14,4,10,4)
    welcome.parentWidget().setProperty("boasVindas",True);welcome.parentWidget().setProperty("heroRedesign",True)
    welcome.addWidget(IconeLabel("settings",35,"actionIcon",54,acento="azul"))
    col=QVBoxLayout();col.setSpacing(4);col.addStretch()
    titulo=label("Bem-vindo ao WinOptimus","heading");titulo.setWordWrap(True);col.addWidget(titulo)
    self.os=label("Manutenção, otimização e ferramentas para o seu Windows","sub");self.os.setWordWrap(True);col.addWidget(self.os);col.addStretch()
    welcome.addLayout(col,1)
    from PySide6.QtWidgets import QWidget
    self.arte_inicio=QWidget();self.arte_inicio.setFixedSize(280,103)
    self.arte_inicio.setAttribute(Qt.WA_TransparentForMouseEvents);welcome.addWidget(self.arte_inicio)

    self.stats=QGridLayout();self.stats.setSpacing(6);l.addLayout(self.stats)
    for nome,ico,acento in (("CPU","cpu","azul"),("GPU","monitor","violeta"),("RAM","activity","verde"),
                     ("Armazenamento","disk","turquesa"),("Rede","network","azul")):
        f=QFrame();f.setObjectName("card");f.setProperty("telemetria",True)
        # Todos os títulos e valores podem encolher; o gráfico e ícone não
        # devem impor a soma dos textos à largura da grade.
        f.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        v=QVBoxLayout(f);v.setContentsMargins(11,8,11,8);v.setSpacing(3)
        top=QHBoxLayout();top.setSpacing(4);top.addWidget(IconeLabel(ico,16,acento=acento));titulo=RotuloElidido(nome,"section");top.addWidget(titulo,1)
        v.addLayout(top)
        a=RotuloElidido("—","metric");a.setProperty("valorTelemetria",True);a.setAlignment(Qt.AlignCenter);a.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        d=RotuloElidido("Aguardando","sub")
        d.setMinimumHeight(d.fontMetrics().height()+2);d.setAlignment(Qt.AlignCenter)
        c=Curve(acento=acento);c.setFixedHeight(32);c.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.gauges.append(None)
        linha=QHBoxLayout();linha.setSpacing(3);linha.addWidget(c,1);linha.addWidget(a,3);v.addLayout(linha);v.addWidget(d)
        self.metrics.append((f,a,d,c))
    self.central_painel=QBoxLayout(QBoxLayout.LeftToRight);self.central_painel.setSpacing(8);l.addLayout(self.central_painel,1)
    analise=box(self.central_painel,weight=1);analise.setSpacing(6);analise.setContentsMargins(14,11,14,11)
    analise.parentWidget().setProperty("blocoInicio",True)
    montar_analise(self,analise)
    rapido=box(self.central_painel,weight=1);rapido.setSpacing(9);rapido.setContentsMargins(14,11,14,11)
    rapido.parentWidget().setProperty("blocoInicio",True)
    titulo_rapido=label("Ações rápidas","section");titulo_rapido.setProperty("tituloInicio",True)
    topo_rapido=QHBoxLayout();topo_rapido.addWidget(titulo_rapido,1);rapido.addLayout(topo_rapido)
    self.atalhos_grid=QGridLayout();self.atalhos_grid.setSpacing(5);rapido.addLayout(self.atalhos_grid,1)
    self.atalhos_cards=[_cartao_atalho(self,*item,acento=acento) for item,acento in zip(ATALHOS,("azul","azul","azul","azul","azul","azul","azul","azul"))]
    categorias=box(l);categorias.setContentsMargins(12,7,12,7);categorias.setSpacing(5)
    categorias.parentWidget().setProperty("blocoInicio",True)
    alternar=button("Mais",lambda:alternar_categorias());self.alternar_categorias=alternar;self.categorias_abertas=False;alternar.setToolTip("Todas as categorias");topo_rapido.addWidget(alternar)
    from PySide6.QtWidgets import QWidget
    corpo_categorias=QWidget();categorias.addWidget(corpo_categorias)
    self.categorias_grid=QGridLayout(corpo_categorias);self.categorias_grid.setContentsMargins(0,0,0,0);self.categorias_grid.setSpacing(5)
    def alternar_categorias():
        """Expande atalhos secundários sem deslocar os indicadores por padrão."""
        aberto=corpo_categorias.isHidden()
        categorias.parentWidget().setVisible(aberto);corpo_categorias.setVisible(aberto);alternar.setText(tr("Ocultar" if aberto else "Mais"))
        self.categorias_abertas=aberto;self.reflow()
    corpo_categorias.hide();categorias.parentWidget().hide()
    self.categorias_cards=[_cartao_atalho(self,NOMES[k],ICONES[k],None,k,desc,acento) for (k,desc),acento in zip(CATEGORIAS,("azul","violeta","verde","ambar","azul","turquesa","verde","ambar"))]
    foot=box(l,True);self.rodape_painel=foot;foot.setContentsMargins(10,5,10,5)
    foot.parentWidget().setProperty("blocoInicio",True)
    self.up=label("—","sub");self.up.setMinimumWidth(0);self.up.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    self.space=self.metrics[3][2]  # O resumo de volumes já está no cartão de armazenamento.
    self.ultima_manutencao=label("Última manutenção: —","sub");self.ultima_manutencao.setMinimumWidth(0)
    self.ultima_manutencao.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    foot.addWidget(self.up,1);foot.addWidget(self.ultima_manutencao,1)
    from tela_atualizacao import verificar_atualizacoes
    foot.addWidget(button("Verificar atualizações",lambda:verificar_atualizacoes(self),"refresh"))


def _grade(grid,widgets,colunas):
    for w in widgets:grid.removeWidget(w)
    for c in range(5):
        grid.setColumnStretch(c,1 if c<colunas else 0)
        grid.setColumnMinimumWidth(c,0)
    for i,w in enumerate(widgets):grid.addWidget(w,i//colunas,i%colunas)


def reflow_painel(self,largura):
    """Ajusta os cartões ao espaço real; não recria widgets nem perde seleção."""
    if not hasattr(self,"central_painel"):return
    self.arte_inicio.setVisible(largura>=760);self.banner_inicio.mostrar_arte(largura>=760)
    horizontal=largura>=800 and sum(self.central_painel.itemAt(i).minimumSize().width() for i in range(self.central_painel.count()))+8<=largura
    self.central_painel.setDirection(QBoxLayout.LeftToRight if horizontal else QBoxLayout.TopToBottom)
    largura_analise=(largura-8)//2-32 if horizontal else largura-32
    botoes=self.analise_detalhes.sizeHint().width()+self.analisar_btn.sizeHint().width()+8
    self.analise_bottom.setDirection(QBoxLayout.LeftToRight if largura_analise>=botoes else QBoxLayout.TopToBottom)
    compacto=self.categorias_abertas and horizontal
    self.arte_inicio.setFixedHeight(76 if compacto else 103)
    nota=100 if compacto else 144 if horizontal and largura_analise>=360 else 112
    self.analise_nota.setFixedSize(nota,nota);self.analise_stack.setMinimumHeight(nota+4)
    # No rodapé compacto, evita que um botão longo concorra com as duas
    # informações de status. Em 16:9 conserva o rodapé horizontal.
    self.rodape_painel.setDirection(QBoxLayout.LeftToRight if largura>=680 else QBoxLayout.TopToBottom)
    cols=4 if largura>=850 or not horizontal and largura>=510 else 2
    for b in self.atalhos_cards:
        fm=b.titulo_atalho.fontMetrics()
        b.icone_atalho.setFixedSize(30 if compacto else 40,30 if compacto else 40)
        altura=max(56 if compacto else 72,8+6+b.icone_atalho.height()+fm.lineSpacing()*(1 if compacto and largura>=1000 else 2))
        b.setMinimumHeight(altura);b.setMaximumHeight(16777215 if horizontal else altura)
        b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding if horizontal else QSizePolicy.Fixed)
    _grade(self.atalhos_grid,self.atalhos_cards,cols)
    for b in self.categorias_cards:
        b.setFixedHeight(max(47,2*b.fontMetrics().lineSpacing()+10) if compacto else 56)
    _grade(self.categorias_grid,self.categorias_cards,4 if largura>=830 else 2 if largura>=380 else 1)


def got_hw(self,r):
    """Atualiza apenas os dados realmente devolvidos pelo inventário."""
    if hasattr(self,"hardware_resumo"):self.hardware_resumo.receber(r)
    if not isinstance(r,dict):
        self.os.setText(tr("Dados indisponíveis"));return
    self.hw=r;self.os.setToolTip(r.get("Windows") or tr("Dados indisponíveis"))



def sensores():
    """As consultas potencialmente demoradas ficam fora da thread de interface."""
    try:g=gpu()
    except Exception:g={}
    try:v=analise_rapida.volumes_locais()
    except Exception:v=[]
    return (g,v)


def got_sensor(self,r):
    self.reading=False
    self.sensor,self.volumes=r if isinstance(r,tuple) and len(r)==2 else ({},[])
    if not isinstance(self.sensor,dict):self.sensor={}
    if hasattr(self,"hardware_resumo"):self.hardware_resumo.receber_volumes(self.volumes)


def tick(self):
    """Atualiza amostras locais apenas na página inicial, sem executar manutenção."""
    if self.pagina_atual!="inicio":return
    if self.counter%6==0 and not self.reading:
        self.reading=True;self.worker(sensores,self.got_sensor)
    self.counter+=1
    try:
        cpu=psutil.cpu_percent();ram=psutil.virtual_memory();net=psutil.net_io_counters()
        t=time.monotonic();dt=max(.01,t-self.prev[0]) if self.prev else 1
        rx,tx=[max(0,(v-self.prev[i])*8e-6/dt) if self.prev else None for i,v in enumerate([net.bytes_recv,net.bytes_sent],1)]
        self.prev=(t,net.bytes_recv,net.bytes_sent)
        total=sum(v[1] for v in self.volumes);livre=sum(v[2] for v in self.volumes)
        uso=100*(total-livre)/total if total else None
        self.up.setText(tr("Atividade")+" • "+str(datetime.timedelta(seconds=int(time.time()-psutil.boot_time()))))
        espaco=f"{len(self.volumes)} un. • {livre/2**30:.1f} GiB livres" if self.volumes else "N/D"
        self.space.setText(espaco)
        detalhes_volume="\n".join(f"{nome}: {(t-f)/t*100:.0f}% • {f/2**30:.1f} GiB livres" for nome,t,f in self.volumes)
        self.space.setToolTip(detalhes_volume or espaco)
        detalhes=[str(self.hw.get("CPU") or "Processador").split(" | ")[0],
                 ((f'{self.sensor["temp"]} °C' if self.sensor.get("temp") is not None else "Temperatura N/D")+" • "+str(self.sensor.get("nome") or self.hw.get("GPU") or "GPU")),
                 f"{ram.used/2**30:.1f} / {ram.total/2**30:.1f} GiB",espaco,f"↑ {tx:.1f} Mbps" if tx is not None else "—"]
        for j,v in enumerate([cpu,self.sensor.get("uso"),ram.percent,uso,rx]):
            _,a,d,c=self.metrics[j]
            if not isinstance(v,(int,float)) or not math.isfinite(v):v=None
            c.append(v)
            if self.gauges[j]:self.gauges[j].set_value(v)
            a.setText("N/D" if v is None else f"{v:.0f}%" if j!=4 else f"↓ {v:.1f} Mbps")
            d.setText(detalhes[j]);d.setToolTip(detalhes_volume if j==3 and detalhes_volume else detalhes[j])
    except Exception:
        # Uma falha nas métricas não dispara nenhuma ação ou aviso modal.
        self.space.setText(tr("Dados indisponíveis"))
