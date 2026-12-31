"""Resumo compacto e detalhes internos da análise rápida, sem ações automáticas."""
import datetime
import time
from PySide6.QtCore import Qt,QObject,Signal,QRectF,QTimer
from PySide6.QtGui import QPainter,QPen,QColor,QFont,QConicalGradient,QBrush
from PySide6.QtWidgets import (QWidget,QBoxLayout,QHBoxLayout,QVBoxLayout,
    QScrollArea,QStackedWidget,QSizePolicy)
from componentes import IconeLabel,box,label,button,barra_progresso,RotuloElidido
from tema import tom,estado_visual,tema_atual
from idioma import tr
import analise_rapida

ICONES=("clean","power","shield","cpu","disk","disk","package")
ESTADO={"sucesso":"Normal","aviso":"Atenção","erro":"Falha","info":"Informativo","neutro":"Inconclusivo"}
RECOMENDACOES={
    "limpeza":"Revise os arquivos na ferramenta Limpeza.",
    "inicio":"Revise os programas de inicialização, se necessário.",
    "seguranca":"Confira a proteção na página Diagnóstico.",
    "dispositivos":"Confira os dispositivos na página Sistema.",
    "discos":"Consulte Saúde dos discos.",
    "espaco":"Revise o espaço em Armazenamento.",
    "programas":"Revise as atualizações na página Programas.",
}

class NotaAnalise(QWidget):
    """Indicador circular sem percentuais fictícios; responde ao tema ativo."""
    def __init__(self):
        super().__init__()
        self.nota=None;self.estado="neutro";self.setFixedSize(112,112)
        self.setAccessibleName(tr("Índice de diagnóstico"))
        self.setToolTip(tr("OK vale 1, atenção 0,5 e falha 0. Informações e consultas inconclusivas não entram na nota."))
    def definir(self,nota,estado):
        """Atualiza a pontuação e seu significado visual."""
        self.nota=nota;self.estado=estado
        self.setAccessibleDescription(tr("Não informado") if nota is None else f"{nota}/100")
        self.update()
    def paintEvent(self,event):
        """Desenha arco e valor central com as cores semânticas do tema."""
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width()/88,self.height()/88)
        r=QRectF(6,6,76,76);p.setPen(QPen(QColor(tom("trilho")),6,Qt.SolidLine,Qt.RoundCap));p.drawArc(r,0,360*16)
        cor=QColor(tom("secundario" if self.estado=="neutro" else self.estado))
        if self.nota is not None:
            amplitude=-round(self.nota*360*16/100)
            if tema_atual()=="escuro":
                # Dois traços estáticos dão profundidade sem efeitos de cena.
                halo=QColor(cor);halo.setAlpha(35)
                p.setPen(QPen(halo,12,Qt.SolidLine,Qt.RoundCap));p.drawArc(r,90*16,amplitude)
                halo.setAlpha(78);p.setPen(QPen(halo,9,Qt.SolidLine,Qt.RoundCap));p.drawArc(r,90*16,amplitude)
            grad=QConicalGradient(r.center(),90)
            grad.setColorAt(0,cor.lighter(120));grad.setColorAt(.5,cor);grad.setColorAt(1,cor.lighter(115))
            p.setPen(QPen(QBrush(grad),6,Qt.SolidLine,Qt.RoundCap));p.drawArc(r,90*16,amplitude)
        f=QFont(self.font());f.setPixelSize(25);f.setBold(True);p.setFont(f);p.setPen(cor)
        p.drawText(QRectF(4,17,80,35),Qt.AlignCenter,"—" if self.nota is None else str(self.nota))
        f.setPixelSize(11);f.setBold(False);p.setFont(f);p.setPen(QColor(tom("secundario")))
        p.drawText(QRectF(4,51,80,22),Qt.AlignCenter,tr("de 100"))
        p.end()

class SinalAnalise(QObject):
    """Transporta cada consulta concluída da thread de análise à interface."""
    etapa=Signal(int)

def montar_analise(self,layout):
    """Monta as duas vistas no mesmo cartão, com rodapé e altura independentes da lista."""
    header=QHBoxLayout();header.addWidget(IconeLabel("activity",22,acento="azul"));titulo=RotuloElidido("Análise rápida do sistema","section");titulo.setProperty("tituloInicio",True);header.addWidget(titulo,1);layout.addLayout(header)
    self.analise_stack=QStackedWidget();self.analise_stack.setMinimumHeight(116)
    self.analise_stack.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);layout.addWidget(self.analise_stack,1)
    resumo=QWidget();r=QHBoxLayout(resumo);r.setContentsMargins(0,2,0,2);r.setSpacing(10)
    self.analise_nota=NotaAnalise();r.addWidget(self.analise_nota,0,Qt.AlignVCenter)
    col=QVBoxLayout();col.setSpacing(3);r.addLayout(col,1);col.addStretch()
    self.analise_titulo=RotuloElidido("Aguardando análise","section");col.addWidget(self.analise_titulo)
    self.analise_ok=RotuloElidido("Inicie para consultar o sistema.","sub");col.addWidget(self.analise_ok)
    self.analise_atencao=RotuloElidido("","sub");col.addWidget(self.analise_atencao)
    self.analise_outros=RotuloElidido("","sub");col.addWidget(self.analise_outros)
    col.addStretch();self.analise_stack.addWidget(resumo)
    # A área de rolagem ocupa somente o espaço do resumo. O conteúdo nunca
    # participa da altura mínima do painel principal.
    self.analise_scroll=QScrollArea();self.analise_scroll.setWidgetResizable(True)
    self.analise_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    self.analise_scroll.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
    corpo=QWidget();corpo.setObjectName("scrollBody");lista=QVBoxLayout(corpo);lista.setContentsMargins(1,1,2,1);lista.setSpacing(5)
    self.analise_scroll.setWidget(corpo);self.analise_stack.addWidget(self.analise_scroll)
    self.analise_linhas={};self.analise_estados={};self.analise_recomendacoes={}
    for (chave,titulo),ico in zip(analise_rapida.ITENS,ICONES):
        cartao=box(lista,True);cartao.setContentsMargins(7,5,7,5);cartao.setSpacing(6)
        cartao.addWidget(IconeLabel(ico,20,"actionIcon",32),0,Qt.AlignTop)
        texto=QVBoxLayout();texto.setSpacing(2);cartao.addLayout(texto,1)
        nome=label(titulo,"actionTitle");nome.setWordWrap(True);texto.addWidget(nome)
        valor=label("—","sub");valor.setWordWrap(True);texto.addWidget(valor)
        rec=label("","sub");rec.setWordWrap(True);rec.hide();texto.addWidget(rec)
        estado=label("—","sub");estado.setWordWrap(True);estado.setMaximumWidth(104);estado.setAlignment(Qt.AlignRight|Qt.AlignVCenter);cartao.addWidget(estado,0,Qt.AlignVCenter)
        self.analise_linhas[chave]=valor;self.analise_estados[chave]=estado;self.analise_recomendacoes[chave]=rec
    lista.addStretch()
    self.analise_data=RotuloElidido("Última análise: —","sub");layout.addWidget(self.analise_data)
    self.analise_resumo=label("Aguardando análise","sub");self.analise_resumo.setWordWrap(True);layout.addWidget(self.analise_resumo)
    self.analise_progresso=barra_progresso(7,False,False);self.analise_progresso.setRange(0,len(analise_rapida.ITENS));self.analise_progresso.hide();layout.addWidget(self.analise_progresso)
    bottom=QBoxLayout(QBoxLayout.LeftToRight);self.analise_bottom=bottom;bottom.setSpacing(5)
    self.analise_detalhes=button("Mais detalhes",lambda:alternar_detalhes(self));self.analise_detalhes.setEnabled(False);bottom.addWidget(self.analise_detalhes)
    self.analisar_btn=button("Iniciar análise",lambda:iniciar_analise(self),"search","blue");bottom.addWidget(self.analisar_btn)
    layout.addLayout(bottom)
    self.analise_sinal=SinalAnalise(self)
    self.analise_sinal.etapa.connect(lambda n:atualizar_progresso(self,n),Qt.QueuedConnection)
    self.analise_timer=QTimer(self);self.analise_timer.setInterval(1000);self.analise_timer.timeout.connect(lambda:atualizar_progresso(self))
    mostrar_analise(self,self.analise_resultado)

def alternar_detalhes(self):
    """Troca a vista interna sem nova análise, janela ou mudança do painel."""
    detalhes=self.analise_stack.currentIndex()==0
    self.analise_stack.setCurrentIndex(1 if detalhes else 0)
    self.analise_detalhes.setText(tr("Voltar ao resumo" if detalhes else "Mais detalhes"))

def contar(n,singular,plural):
    """Rótulo de contagem com concordância e tradução."""
    return f"{n} "+tr(singular if n==1 else plural)

def mostrar_analise(self,dados):
    """Exibe somente resultados válidos; a nota não substitui diagnóstico técnico."""
    resumo=analise_rapida.resumir(dados)
    if resumo is None:return
    self.analise_resultado=dados
    c=resumo["contagem"];estados=resumo["estados"]
    for chave,(_,valor) in dados["resultados"].items():
        estado=estados[chave];w=self.analise_linhas[chave];w.setText(analise_rapida.apresentar(valor,tr))
        badge=self.analise_estados[chave];badge.setText(tr(ESTADO[estado]));estado_visual(badge,estado)
        rec=self.analise_recomendacoes[chave];rec.setText(tr(RECOMENDACOES[chave]));rec.setVisible(estado in ("aviso","erro"))
    papel="erro" if c["erro"] else "aviso" if c["aviso"] else "sucesso" if resumo["nota"] is not None else "neutro"
    titulo={"erro":"Falhas identificadas","aviso":"Requer atenção","sucesso":"Sem alertas confirmados","neutro":"Sem avaliação suficiente"}[papel]
    self.analise_nota.definir(resumo["nota"],papel);self.analise_titulo.setText(tr(titulo));estado_visual(self.analise_titulo,papel)
    self.analise_ok.setText(contar(c["sucesso"],"verificação satisfatória","verificações satisfatórias"));estado_visual(self.analise_ok,"sucesso" if c["sucesso"] else "neutro")
    self.analise_atencao.setText(contar(c["aviso"]+c["erro"],"recomendação de manutenção","recomendações de manutenção"));estado_visual(self.analise_atencao,papel if papel in ("aviso","erro") else "neutro")
    self.analise_outros.setText(contar(c["info"],"informativa","informativas")+" · "+contar(c["neutro"],"inconclusiva","inconclusivas"))
    self.analise_resumo.setText(f'{len(analise_rapida.ITENS)-c["neutro"]}/{len(analise_rapida.ITENS)} '+tr("consultas com resultado"))
    self.analise_data.setText(tr("Última análise")+": "+datetime.datetime.fromtimestamp(dados["data"]).strftime("%d/%m/%Y %H:%M"))
    self.analisar_btn.setText(tr("Analisar novamente"));self.analise_detalhes.setEnabled(True)

def atualizar_progresso(self,n=None):
    """Mostra consultas efetivamente concluídas, mais tempo decorrido real."""
    if not self.analise_ativa:return
    if n is not None:self.analise_progresso.setValue(n)
    duracao=str(datetime.timedelta(seconds=int(time.monotonic()-self.analise_inicio)))
    self.analise_resumo.setText(tr("Analisando…")+f" {self.analise_progresso.value()}/{len(analise_rapida.ITENS)} · {duracao}")

def iniciar_analise(self):
    """Uma leitura explícita em segundo plano; mantém o último resultado se falhar."""
    if self.analise_ativa:return
    if self.busy:
        self.analise_resumo.setText(tr("Aguarde a manutenção atual."));return
    self.analise_ativa=True;self.analisar_btn.setEnabled(False)
    self.analise_inicio=time.monotonic();self.analise_progresso.setValue(0);self.analise_progresso.show()
    atualizar_progresso(self);self.analise_timer.start()
    def receber(dados):
        self.analise_ativa=False;self.analisar_btn.setEnabled(True);self.analise_timer.stop();self.analise_progresso.hide()
        if isinstance(dados,Exception) or analise_rapida.validar(dados) is None:
            self.analise_resumo.setText(tr("Análise indisponível"));return
        mostrar_analise(self,dados)
        try:analise_rapida.salvar_cache(self.analise_cache,dados)
        except (OSError,ValueError):self.analise_data.setToolTip(tr("Resultado disponível nesta sessão."))
    self.worker(lambda:analise_rapida.analisar(self.analise_sinal.etapa.emit),receber)
