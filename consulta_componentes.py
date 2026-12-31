"""Apresentações reutilizáveis para consultas nativas, sem acesso ao Windows."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout,QHBoxLayout,QVBoxLayout,QWidget
from componentes import box,label,cartao_grade
from consultas_windows import formatar

# Estados de cada proteção são independentes: não extrapolam a saúde do PC.
def protecao(valor):
    """Converte apenas booleanos reais, preservando indisponibilidade."""
    if valor is True:return "Ativada","sucesso"
    if valor is False:return "Desativada","aviso"
    return "Não informado","neutro"

def idade_dias(valor):
    """O valor UInt32 máximo não representa uma idade utilizável."""
    if type(valor) is not int or not 0<=valor<4294967295:return "Não informado"
    return "Hoje" if valor==0 else f"{valor} dia(s)"

def resumo_cards(layout,titulos,posicao=None):
    """Cria contadores compactos; ausência de consulta é diferente de zero."""
    row=QHBoxLayout();valores=[]
    if posicao is None:layout.addLayout(row)
    else:layout.insertLayout(posicao,row)
    for titulo in titulos:
        c=box(row,weight=1);c.setContentsMargins(12,6,12,6);c.setSpacing(2)
        v=label("—","metric");c.addWidget(v)
        t=label(titulo,"sub");t.setWordWrap(True);c.addWidget(t);valores.append(v)
    return valores

def resumo_linha(layout,titulos):
    """Contadores discretos para listas longas, sem consumir duas caixas grandes."""
    row=QHBoxLayout();row.setSpacing(8);layout.addLayout(row);valores=[]
    for titulo in titulos:
        row.addWidget(label(titulo,"sub"))
        v=label("—","section");row.addWidget(v);valores.append(v)
        row.addSpacing(10)
    row.addStretch()
    return valores

def mostrar_resumo(widgets,valores=None):
    """Atualiza todos os contadores sempre, inclusive em falha."""
    for i,w in enumerate(widgets):w.setText(str(valores[i]) if valores is not None else "—")

def campos_cartao(card,campos):
    """Campos curtos selecionáveis, com largura adaptável e ausência explícita."""
    for titulo,valor in campos:
        linha=QHBoxLayout()
        t=label(titulo,"sub");t.setWordWrap(True);linha.addWidget(t,1)
        v=label(str(valor));v.setWordWrap(True);v.setTextInteractionFlags(Qt.TextSelectableByMouse);linha.addWidget(v,2)
        card.addLayout(linha)

def render_seguranca(layout,dados):
    """Mostra somente os dados reportados pelo Microsoft Defender."""
    if len(dados)!=1:
        nota=label("Estado do Microsoft Defender indisponível. Não é possível concluir a proteção do computador.","warning")
        nota.setWordWrap(True);layout.addWidget(nota);return
    d=dados[0]
    wrap=QWidget();grid=QGridLayout(wrap);grid.setContentsMargins(0,0,0,0);layout.addWidget(wrap)
    for i,(titulo,k) in enumerate((("Antivírus","AntivirusEnabled"),("Proteção em tempo real","RealTimeProtectionEnabled"))):
        card=cartao_grade(grid,i,titulo,"shield")
        texto,estado=protecao(d.get(k))
        card.addWidget(label(texto,{"sucesso":"success","aviso":"warning","neutro":"sub"}[estado]))
    card=cartao_grade(grid,2,"Definições","refresh")
    campos_cartao(card,(("Versão",formatar("AntivirusSignatureVersion",d.get("AntivirusSignatureVersion"))),
                        ("Idade",idade_dias(d.get("AntivirusSignatureAge")))))
    card=cartao_grade(grid,3,"Verificações registradas","history")
    campos_cartao(card,(("Rápida",idade_dias(d.get("QuickScanAge"))),("Completa",idade_dias(d.get("FullScanAge")))))
    nota=label("Estado informado pelo Defender. Consulte Firewall e Ameaças nas abas; a ausência de registros não certifica a segurança do PC.","sub")
    nota.setWordWrap(True);layout.addWidget(nota)

def render_estatisticas(layout,dados,pesquisa=""):
    """Exibe contadores acumulados por interface; nunca os interpreta como velocidade."""
    if not dados:
        layout.addWidget(label("Nenhum contador disponível.","sub"));return
    wrap=QWidget();grid=QGridLayout(wrap);grid.setContentsMargins(0,0,0,0);layout.addWidget(wrap)
    i=0
    for d in dados:
        if pesquisa and not any(pesquisa in str(v).casefold() for v in d.values()):continue
        card=cartao_grade(grid,i,str(d.get("Name") or "Adaptador"),"network");i+=1
        linha=QHBoxLayout();card.addLayout(linha)
        for titulo,k in (("Recebido","ReceivedBytes"),("Enviado","SentBytes")):
            c=QVBoxLayout();c.addWidget(label(titulo,"sub"))
            v=label(formatar(k,d.get(k)),"metric");v.setWordWrap(True);c.addWidget(v);linha.addLayout(c,1)
        campos_cartao(card,tuple((titulo,formatar(k,d.get(k))) for titulo,k in (
            ("Pacotes RX","ReceivedUnicastPackets"),("Pacotes TX","SentUnicastPackets"),
            ("Erros RX","ReceivedPacketErrors"),("Erros TX","OutboundPacketErrors"))))
    if not i:layout.addWidget(label("Nenhum adaptador corresponde ao filtro.","sub"))
    nota=label("Contadores acumulados do adaptador, sujeitos a reinicialização. Não representam a velocidade atual da internet.","sub")
    nota.setWordWrap(True);layout.addWidget(nota)
