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
from tema import estado_visual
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
    ("Limpeza completa","clean","Limpeza completa",None),
    ("Otimizar Windows","activity",None,"otimizacao"),
    ("Reparar Windows","repair","Reparar Windows",None),
    ("Ponto de restauração","history","Ponto de restauração",None),
    ("Gerenciar aplicativos","package","Gerenciar aplicativos",None),
    ("Modo de Jogo","game","Jogos e gráficos",None),
    ("Diagnosticar rede","network","Diagnosticar rede",None),
    ("Remover malware","shield","Remover malware",None),
)


def _cartao_atalho(self,titulo,icone,acao,pagina,descricao=None):
    """Atalho visual; ações usam o mesmo despachante e páginas a mesma navegação."""
    b=self.action(acao) if acao else button(titulo,lambda:self.go(pagina))
    b.setText("");b.setObjectName("action")
    b.setAccessibleName(tr(titulo))
    b.setMinimumWidth(0);b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    b.setFixedHeight(56 if descricao is not None else 62)
    l=QHBoxLayout(b) if descricao is not None else QVBoxLayout(b)
    l.setContentsMargins(7,4,7,4);l.setSpacing(3)
    ic=IconeLabel(icone,23,"actionIcon",32 if descricao is not None else 28)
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
        l.addWidget(nome,1)
        b.titulo_atalho=nome;b.icone_atalho=ic
        b.setToolTip(tr(titulo))
    for w in (ic,nome):w.setAttribute(Qt.WA_TransparentForMouseEvents)
    return b


def dashboard(self,l):
    """Monta o novo painel; a análise só inicia ao pressionar o botão."""
    self.analise_ativa=False
    self.analise_cache=DATA/"analise_rapida.json"
    self.analise_resultado=analise_rapida.ler_cache(self.analise_cache)
    self.volumes=[]
    # Telemetria leve permanece independente da análise.
    welcome=box(l,True);welcome.setContentsMargins(10,5,10,5)
    welcome.addWidget(IconeLabel("monitor",25,"actionIcon",36))
    col=QVBoxLayout();col.setSpacing(1)
    titulo=label("Bem-vindo ao WinOptimus","heading");titulo.setWordWrap(True);col.addWidget(titulo)
    self.os=label("Informações do sistema","sub");self.os.setWordWrap(True);col.addWidget(self.os)
    welcome.addLayout(col,1)
    welcome.addWidget(self.action("Hardware","cpu"),0)
    self.stats=QGridLayout();self.stats.setSpacing(6);l.addLayout(self.stats)
    for nome,ico in (("CPU","cpu"),("GPU","monitor"),("Memória RAM","activity"),
                     ("Armazenamento","disk"),("Rede","network")):
        f=QFrame();f.setObjectName("card")
        # Todos os títulos e valores podem encolher; o gráfico e ícone não
        # devem impor a soma dos textos à largura da grade.
        f.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        v=QVBoxLayout(f);v.setContentsMargins(9,5,9,5);v.setSpacing(2)
        top=QHBoxLayout();top.setSpacing(4);top.addWidget(IconeLabel(ico,16));titulo=RotuloElidido(nome,"section");top.addWidget(titulo,1)
        v.addLayout(top)
        a=label("—","metric");a.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        d=RotuloElidido("Aguardando","sub")
        d.setFixedHeight(20)
        c=Curve();c.setFixedHeight(17)
        self.gauges.append(None)
        v.addWidget(a);v.addWidget(d);v.addWidget(c)
        self.metrics.append((f,a,d,c))
    self.central_painel=QBoxLayout(QBoxLayout.LeftToRight);self.central_painel.setSpacing(8);l.addLayout(self.central_painel)
    analise=box(self.central_painel,weight=1);analise.setSpacing(4)
    header=QHBoxLayout();header.addWidget(IconeLabel("activity",22));titulo=label("Análise rápida do sistema","section");titulo.setWordWrap(True);header.addWidget(titulo,1);analise.addLayout(header)
    self.analise_linhas={}
    for chave,titulo in analise_rapida.ITENS:
        row=QHBoxLayout();row.setSpacing(5)
        n=RotuloElidido(titulo)
        row.addWidget(n,1)
        valor=RotuloElidido("—","sub");valor.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        row.addWidget(valor,1);analise.addLayout(row)
        self.analise_linhas[chave]=valor
    bottom=QBoxLayout(QBoxLayout.LeftToRight);self.analise_bottom=bottom;self.analise_resumo=label("Aguardando análise","sub");self.analise_resumo.setWordWrap(True);bottom.addWidget(self.analise_resumo,1)
    self.analisar_btn=button("Iniciar análise",lambda:iniciar_analise(self),"search","blue")
    bottom.addWidget(self.analisar_btn);analise.addLayout(bottom)
    rapido=box(self.central_painel,weight=1);rapido.setSpacing(6)
    rapido.addWidget(label("Ações rápidas","section"))
    self.atalhos_grid=QGridLayout();self.atalhos_grid.setSpacing(5);rapido.addLayout(self.atalhos_grid)
    self.atalhos_cards=[_cartao_atalho(self,*item) for item in ATALHOS]
    rapido.addStretch()
    categorias=box(l);categorias.setContentsMargins(12,7,12,7);categorias.setSpacing(5)
    categorias.addWidget(label("Categorias de ferramentas","section"))
    self.categorias_grid=QGridLayout();self.categorias_grid.setSpacing(5);categorias.addLayout(self.categorias_grid)
    self.categorias_cards=[_cartao_atalho(self,NOMES[k],ICONES[k],None,k,desc) for k,desc in CATEGORIAS]
    foot=box(l,True);self.rodape_painel=foot;foot.setContentsMargins(10,5,10,5)
    self.up=label("—","sub");self.up.setMinimumWidth(0);self.up.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    self.space=self.metrics[3][2]  # O resumo de volumes já está no cartão de armazenamento.
    self.ultima_manutencao=label("Última manutenção: —","sub");self.ultima_manutencao.setMinimumWidth(0)
    self.ultima_manutencao.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    foot.addWidget(self.up,1);foot.addWidget(self.ultima_manutencao,1)
    from tela_atualizacao import verificar_atualizacoes
    foot.addWidget(button("Verificar atualizações",lambda:verificar_atualizacoes(self),"refresh"))
    self.analise_data=label("Última análise: —","sub");self.analise_data.setWordWrap(True)
    analise.insertWidget(1,self.analise_data)
    mostrar_analise(self,self.analise_resultado)


def _grade(grid,widgets,colunas):
    for w in widgets:grid.removeWidget(w)
    for c in range(4):
        grid.setColumnStretch(c,1 if c<colunas else 0)
        grid.setColumnMinimumWidth(c,0)
    for i,w in enumerate(widgets):grid.addWidget(w,i//colunas,i%colunas)


def reflow_painel(self,largura):
    """Ajusta os cartões ao espaço real; não recria widgets nem perde seleção."""
    if not hasattr(self,"central_painel"):return
    horizontal=largura>=800 and sum(self.central_painel.itemAt(i).minimumSize().width() for i in range(self.central_painel.count()))+8<=largura
    self.central_painel.setDirection(QBoxLayout.LeftToRight if horizontal else QBoxLayout.TopToBottom)
    self.analise_bottom.setDirection(QBoxLayout.LeftToRight if largura>=680 else QBoxLayout.TopToBottom)
    # No rodapé compacto, evita que um botão longo concorra com as duas
    # informações de status. Em 16:9 conserva o rodapé horizontal.
    self.rodape_painel.setDirection(QBoxLayout.LeftToRight if largura>=680 else QBoxLayout.TopToBottom)
    cols=4 if largura>=850 or not horizontal and largura>=510 else 2
    for b in self.atalhos_cards:
        fm=b.titulo_atalho.fontMetrics()
        b.setFixedHeight(max(62,8+3+b.icone_atalho.height()+2*fm.lineSpacing()))
    _grade(self.atalhos_grid,self.atalhos_cards,cols)
    _grade(self.categorias_grid,self.categorias_cards,4 if largura>=830 else 2 if largura>=380 else 1)


def mostrar_analise(self,dados):
    """Resultados desconhecidos continuam explicitamente desconhecidos."""
    dados=analise_rapida.validar(dados)
    if not dados:return
    self.analise_resultado=dados
    for chave,(estado,valor) in dados["resultados"].items():
        w=self.analise_linhas[chave];w.setText(analise_rapida.apresentar(valor,tr));estado_visual(w,estado)
    confirmados=sum(estado!="neutro" for estado,_ in dados["resultados"].values())
    self.analise_resumo.setText(f"{confirmados}/{len(analise_rapida.ITENS)} "+tr("consultas com resultado"))
    self.analise_data.setText(tr("Última análise")+": "+datetime.datetime.fromtimestamp(dados["data"]).strftime("%d/%m/%Y %H:%M"))
    self.analisar_btn.setText(tr("Analisar novamente"))


def iniciar_analise(self):
    """Um clique explícito inicia uma única tarefa de leitura em segundo plano."""
    if self.analise_ativa:return
    if self.busy:
        self.analise_resumo.setText(tr("Aguarde a manutenção atual."));return
    self.analise_ativa=True;self.analisar_btn.setEnabled(False)
    self.analise_resumo.setText(tr("Analisando…"))
    def receber(dados):
        self.analise_ativa=False;self.analisar_btn.setEnabled(True)
        if isinstance(dados,Exception) or analise_rapida.validar(dados) is None:
            self.analise_resumo.setText(tr("Análise indisponível"));return
        mostrar_analise(self,dados)
        try:analise_rapida.salvar_cache(self.analise_cache,dados)
        except (OSError,ValueError):self.analise_data.setToolTip(tr("Resultado disponível nesta sessão."))
    self.worker(analise_rapida.analisar,receber)


def got_hw(self,r):
    """Atualiza apenas os dados realmente devolvidos pelo inventário."""
    if not isinstance(r,dict):
        self.os.setText(tr("Dados indisponíveis"));return
    self.hw=r;self.os.setText(r.get("Windows") or tr("Dados indisponíveis"))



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
