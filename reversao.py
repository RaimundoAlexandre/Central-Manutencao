"""Central de reversão: reúne os registros existentes, sem criar um segundo diário."""
from dataclasses import dataclass
from copy import deepcopy
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QBoxLayout,QGridLayout,QSizePolicy
from componentes import box,label,button,cartao_grade,barra_progresso,IconeLabel
from consulta_componentes import resumo_cards,mostrar_resumo
from visual import confirmar
from ilustracoes import ilustracao

FONTES={
    "ajustes":("Ajustes do Windows","Preferências registradas da conta.","settings"),
    "politicas":("Políticas de grupo","Restauro conjunto das políticas locais registradas.","shield"),
    "privacidade":("Privacidade do Windows e Office","Políticas registradas individualmente.","shield"),
    "inicio":("Inicialização","Entradas suspensas pelo WinOptimus na conta atual.","power"),
}

@dataclass(frozen=True)
class Registro:
    """Identidade e valores revisados; não são obtidos do texto da interface."""
    fonte:str
    chave:str
    titulo:str
    descricao:str
    snapshot:object
    bloqueio:str=""

def valor_texto(v):
    """Distingue ausência original de zero numérico."""
    return "Não configurado" if v is None else str(v)

def ajustes():
    import otimizacoes as m
    ctx=m.contexto();sid,estados=m.consultar(ctx);prev=m.diario(m.caminho(sid))
    return [Registro("ajustes",k,m.AJUSTES[k].titulo,
        "Valor original: "+valor_texto(v["original"]),deepcopy((sid,v)),
        estados[k][2] or ("" if estados[k][1]==v else "Registro mudou; consulte novamente."))
        for k,v in prev.items()]

def politicas():
    import politicas as m
    m.verificar_pc();prev=m.diario()
    if not prev:return []
    nomes={"auto":"Atualizações automáticas","peer":"Distribuição de atualizações","band":"Limite de banda",
        "active":"Horário ativo","start":"Início do horário ativo","end":"Fim do horário ativo"}
    bloqueio=""
    for k,v in prev.items():
        if m.ler(k) not in (v["original"],v["aplicado"]):bloqueio="Política alterada externamente."
    texto="\n".join(nomes[k]+": "+valor_texto(v["original"]) for k,v in prev.items())
    return [Registro("politicas","grupo","Restaurar políticas registradas",texto,deepcopy(prev),bloqueio)]

def privacidade():
    import privacidade_windows as m
    ctx=m.contexto();out=[]
    for k in m.FIELDS:
        try:
            v=m.anterior(k,ctx)
            if v is None:continue
            atual=m.ler(k)
            erro="" if atual==v["aplicado"] else "Política alterada externamente."
            desc="Original: "+m.FIELDS[k][3].get(v["original"],"Não configurada")
            out.append(Registro("privacidade",k,m.DESCRIPTIONS[k][0],desc,deepcopy((ctx[0],v)),erro))
        except Exception as e:
            out.append(Registro("privacidade",k,m.DESCRIPTIONS[k][0],"Consulta indisponível",None,str(e)))
    return out

def inicio():
    import inicializacao as m
    sid=m.conta();ativos=m.valores(m.RUN);backup=m.valores(m.BACKUP);aprov=m.aprovacoes()
    nomes={k.casefold() for k in ativos}
    rows=[Registro("inicio",k,k,"Recolocar na inicialização da conta atual.",(sid,v),
        "Entrada conflitante ou controlada pelo Windows." if k.casefold() in nomes or aprov.get(k.casefold(),True) is not True else "")
        for k,v in backup.items()]
    for escopo,ativos,suspensos,ap in m.escopos_maquina():
        for k,v in suspensos.items():
            bloqueio="Entrada conflitante ou controlada pelo Windows." if any(n.casefold()==k.casefold() for n in ativos) or ap.get(k.casefold(),True) is not True else ""
            rows.append(Registro("inicio",k,k,"Recolocar na inicialização: "+escopo,(sid,v,escopo),bloqueio))
    return rows

def consultar():
    """Falha de uma fonte não oculta as demais nem é interpretada como zero."""
    saida={}
    for chave,fn in (("ajustes",ajustes),("politicas",politicas),("privacidade",privacidade),("inicio",inicio)):
        try:saida[chave]=fn()
        except Exception as e:saida[chave]=e
    return saida

def restaurar(r):
    """Revalida o registro consultado e delega a alteração ao motor original."""
    if r.bloqueio:raise ValueError("Registro bloqueado.")
    if r.fonte=="ajustes":
        import otimizacoes as m
        sid,v=r.snapshot
        if m.contexto()[0]!=sid or m.diario(m.caminho(sid)).get(r.chave)!=v:
            raise ValueError("Registro mudou; consulte novamente.")
        _,ok,erros=m.aplicar(sid,{r.chave:(v["aplicado"],v["original"],True)})
        if erros or r.chave not in ok:raise RuntimeError("; ".join(erros) or "Restauração não confirmada.")
    elif r.fonte=="politicas":
        import politicas as m
        m.transacao({},True,esperado=r.snapshot)
    elif r.fonte=="privacidade":
        import privacidade_windows as m
        m.alterar(r.chave,None,True,esperado=r.snapshot)
    elif r.fonte=="inicio":
        import inicializacao as m
        sid,v,*escopo=r.snapshot
        if escopo:m.mover(r.chave,v,True,sid_esperado=sid,escopo=escopo[0])
        else:m.mover(r.chave,v,True,sid_esperado=sid)
    else:raise ValueError("Origem não reconhecida.")
    return "Concluído","O motor confirmou a restauração registrada. Algumas preferências exigem entrar novamente na sessão."

class PainelReversao(QWidget):
    """Consulta em segundo plano e revisão de um registro por vez."""
    def __init__(self,janela):
        super().__init__(janela);self.janela=janela;self.ocupado=False;self.iniciado=False;self.dados={}
        l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(9)

        row=QBoxLayout(QBoxLayout.LeftToRight);l.addLayout(row);self.acoes=row
        self.refresh=button("Atualizar registros",self.carregar,"refresh","blue");row.addWidget(self.refresh)
        row.addWidget(button("Consultar histórico",lambda:janela.go("historico"),"history"));row.addStretch()
        self.notice=label("Consulte as alterações registradas para restaurar os valores anteriores.","sub");self.notice.setWordWrap(True);l.addWidget(self.notice)
        self.progresso=barra_progresso(12,True,False);self.progresso.hide();l.addWidget(self.progresso)
        # Os registros rolam independentemente do resumo e das ações.
        from componentes import area_interna
        corpo=QWidget();corpo_layout=QVBoxLayout(corpo);corpo_layout.setContentsMargins(0,0,5,0)
        self.composicao=QBoxLayout(QBoxLayout.LeftToRight);corpo_layout.addLayout(self.composicao)
        explicacao=box(self.composicao,weight=2);explicacao.setContentsMargins(14,14,14,14);explicacao.setSpacing(9);explicacao.parentWidget().setProperty("heroRedesign",True)
        explicacao.addWidget(ilustracao("restauracao",150,128),0,Qt.AlignHCenter)
        titulo=label("Restauração segura","heading");titulo.setWordWrap(True);titulo.setAlignment(Qt.AlignCenter);explicacao.addWidget(titulo)
        texto=label("Desfaça preferências e políticas registradas pelo WinOptimus. Revise cada alteração antes de restaurar.","sub");texto.setWordWrap(True);texto.setAlignment(Qt.AlignCenter);explicacao.addWidget(texto)
        self.resumos=resumo_cards(explicacao,("Disponíveis","Bloqueios / falhas"))
        # O resumo não exige a soma das larguras dos dois contadores.
        for valor in self.resumos:
            quadro=valor.parentWidget();quadro.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.composicao.setAlignment(explicacao.parentWidget(),Qt.AlignTop)
        lista=QWidget();self.grid=QGridLayout(lista);self.grid.setContentsMargins(0,0,0,0);self.grid.setSpacing(7)
        self.composicao.addWidget(lista,3);corpo_layout.addStretch()
        l.addWidget(area_interna(corpo),1)
        self.cards={};self.contagens={};self.colunas=2;self.categorias_corpo={}
        for i,(fonte,(titulo,desc,icone)) in enumerate(FONTES.items()):
            quadro=QWidget();c=QVBoxLayout(quadro);c.setContentsMargins(0,0,0,0);c.setSpacing(3)
            linha=box(c,True);linha.setContentsMargins(12,9,12,9);linha.setSpacing(12);linha.parentWidget().setProperty("linhaCompacta",True);linha.parentWidget().setMinimumHeight(68)
            linha.addWidget(IconeLabel(icone,24,"actionIcon",36))
            texto=QVBoxLayout();texto.setSpacing(2);linha.addLayout(texto,1)
            t=label(titulo,"section");t.setWordWrap(True);texto.addWidget(t)
            cont=label("Aguardando consulta","sub");texto.addWidget(cont);self.contagens[fonte]=cont
            corpo=QWidget();b=QVBoxLayout(corpo);b.setContentsMargins(4,2,4,3);b.setSpacing(4)
            abrir=button("Ver ›",lambda w=corpo:w.setVisible(w.isHidden()))
            abrir.setToolTip(desc);linha.addWidget(abrir)
            c.addWidget(corpo);corpo.hide();self.categorias_corpo[fonte]=corpo
            self.cards[fonte]=b;self.grid.addWidget(quadro,i,0)
        self.grid.setRowStretch(len(FONTES),1)
        nota=label("Somente alterações registradas são reversíveis aqui. Limpeza, formatação e exclusão de arquivos não são desfeitas.","warning");nota.setWordWrap(True);l.addWidget(nota)
        self.render()

    def reflow(self,largura):
        """Preserva duas colunas no painel amplo e empilha cartões em telas estreitas."""
        self.acoes.setDirection(QBoxLayout.LeftToRight if largura>=800 else QBoxLayout.TopToBottom)
        minimo=sum(self.composicao.itemAt(i).minimumSize().width() for i in range(self.composicao.count()))+self.composicao.spacing()
        colunas=2 if largura>=800 and minimo+16<=largura else 1
        if self.colunas==colunas:return
        self.colunas=colunas
        self.composicao.setDirection(QBoxLayout.LeftToRight if colunas==2 else QBoxLayout.TopToBottom)

    def carregar(self):
        """Consulta explícita; nenhum ajuste é executado ao navegar."""
        if self.ocupado or (self.janela.busy and getattr(self.janela,"pending",("", ""))[1]=="reversao"):return
        self.iniciado=True;self.ocupado=True;self.refresh.setEnabled(False);self.progresso.show()
        self.notice.setText("Consultando registros…");self.dados={};self.render()
        self.janela.worker(consultar,self.receber)

    def receber(self,r):
        """Apresenta resultados independentes e elimina estados antigos."""
        self.ocupado=False;self.refresh.setEnabled(True);self.progresso.hide()
        self.dados={k:r for k in FONTES} if isinstance(r,Exception) else r
        self.notice.setText("Revise o item desejado antes de restaurar.");self.render()

    def render(self):
        """Cartões compactos; não seleciona nem restaura automaticamente."""
        disponiveis=bloqueados=0;self.botoes=[]
        for fonte,c in self.cards.items():
            while c.count():
                item=c.takeAt(0)
                if item.widget():item.widget().hide();item.widget().deleteLater()
            dados=self.dados.get(fonte)
            self.contagens[fonte].setText("Ainda não consultado" if dados is None else "Consulta indisponível" if isinstance(dados,Exception) else f"{len(dados)} registro(s)")
            if dados is None or isinstance(dados,Exception) or not dados:
                msg="Consulta em andamento…" if self.ocupado else "Atualize os registros para consultar." if dados is None else str(dados)[:200] if isinstance(dados,Exception) else "Nenhuma alteração registrada."
                t=label(msg,"warning" if isinstance(dados,Exception) else "sub");t.setWordWrap(True);c.addWidget(t)
                bloqueados+=int(isinstance(dados,Exception));continue
            for r in dados:
                row=box(c,style="card");row.setContentsMargins(8,6,8,6);row.setSpacing(3)
                t=label(r.titulo,"section");t.setWordWrap(True);row.addWidget(t)
                d=label(r.descricao,"sub");d.setWordWrap(True);row.addWidget(d)
                if r.bloqueio:
                    msg=label(r.bloqueio[:200],"warning");msg.setWordWrap(True);row.addWidget(msg);bloqueados+=1
                else:
                    b=button("Revisar restauração",lambda registro=r:self.revisar(registro));row.addWidget(b);self.botoes.append(b);disponiveis+=1
        mostrar_resumo(self.resumos,(disponiveis,bloqueados) if self.dados else None)

    def revisar(self,r):
        """Uma única confirmação, com o alvo e valor original; respeita a fila."""
        j=self.janela;p=j.painel_otimizacoes
        if self.ocupado or j.busy or p.ocupado or p.pendentes():
            self.notice.setText("Conclua a manutenção ou descarte os ajustes pendentes.");return
        if r.bloqueio or r not in self.dados.get(r.fonte,[]):return
        if not confirmar(self,r.titulo+"\n\n"+r.descricao+"\n\nRestaurar a configuração registrada?","Restaurar"):return
        if j.busy or p.ocupado or p.pendentes():return
        j.dispatch("Reversão","reversao",lambda:restaurar(r))
