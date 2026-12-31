"""Ajustes do Windows, seleção pendente e reversão explícita na página Otimização."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QBoxLayout,QLineEdit
from componentes import box,label,button,Interruptor,IconeLabel,area_interna
from tema import estado_visual
from visual import confirmar
from sistema import launch
import otimizacoes as motor

class PainelOtimizacoes(QWidget):
    """Lista compacta; consultas no worker da janela e mutações após uma única revisão."""
    def __init__(self,janela):
        super().__init__()
        self.janela=janela;self.estado={};self.sid=None;self.ocupado=False;self.escrita=False;self.iniciado=False
        self.rows={};self.linhas=[];self.cartoes=[];self.controles=[];self.grupo=None
        l=QVBoxLayout(self);l.setContentsMargins(0,8,0,0);l.setSpacing(7)
        desc=label("Preferências do Windows. Apenas escolhas revisadas serão aplicadas.","sub");self.descricao=desc
        desc.setWordWrap(True);l.addWidget(desc)
        topo=QBoxLayout(QBoxLayout.LeftToRight);l.addLayout(topo);self.linhas.append(topo)
        self.busca=QLineEdit();self.busca.setPlaceholderText("Pesquisar ajustes…");topo.addWidget(self.busca,1)
        self.recomendados=button("Marcar recomendados",self.marcar);topo.addWidget(self.recomendados)
        self.atualizar=button("Atualizar",self.carregar,"refresh");topo.addWidget(self.atualizar)
        acoes=QBoxLayout(QBoxLayout.LeftToRight);l.addLayout(acoes);self.linhas.append(acoes)
        self.notice=label("Consulte os ajustes para editar.","sub");self.notice.setWordWrap(True);acoes.addWidget(self.notice,1)
        self.descartar=button("Descartar",self.repor);acoes.addWidget(self.descartar)
        self.apply=button("Aplicar alterações",self.aplicar,style="blue");acoes.addWidget(self.apply)
        # O filtro e as ações permanecem fixos; apenas a lista de ajustes rola.
        corpo=QWidget();l.addWidget(area_interna(corpo),1)
        l=QVBoxLayout(corpo);l.setContentsMargins(0,0,5,0);l.setSpacing(7)
        self.titulo_grupo=label("Preferências do Windows","section");l.addWidget(self.titulo_grupo)
        for k,a in motor.AJUSTES.items():
            card=box(l,True);card.setContentsMargins(11,7,11,7);card.setSpacing(9);self.cartoes.append(card)
            card.addWidget(IconeLabel("settings" if not a.politica else "shield",24,"actionIcon",34))
            col=QVBoxLayout();col.setSpacing(2);card.addLayout(col,1)
            titulo=label(a.titulo,"section");titulo.setWordWrap(True);col.addWidget(titulo)
            descricao=label(a.descricao,"sub");descricao.setWordWrap(True);col.addWidget(descricao)
            status=label("Aguardando consulta","sub");status.setWordWrap(True);col.addWidget(status)
            ctrl=QBoxLayout(QBoxLayout.LeftToRight);ctrl.setSpacing(7);card.addLayout(ctrl);self.controles.append(ctrl)
            tag=label("Recomendado" if a.recomendado else "Preferência","success" if a.recomendado else "sub")
            tag.setWordWrap(True);ctrl.addWidget(tag,0,Qt.AlignVCenter)
            chk=Interruptor();chk.setAccessibleName(a.titulo)
            chk.setTristate(True);chk.setCheckState(Qt.PartiallyChecked)
            chk.checkStateChanged.connect(self.atualizar_estado);ctrl.addWidget(chk,0,Qt.AlignVCenter)
            restore=button("Desfazer",lambda key=k:self.restaurar(key));ctrl.addWidget(restore,0,Qt.AlignVCenter)
            restore.hide()
            self.rows[k]=(card.parentWidget(),chk,status,restore)
        self.fallback=button("Abrir opções da barra de tarefas",lambda:self.nativo("ms-settings:taskbar"))
        l.addWidget(self.fallback,0,Qt.AlignLeft);self.fallback.hide()
        self.nativos=[]
        self.titulo_nativos=label("Sugestões e aplicações","section");l.addWidget(self.titulo_nativos)
        for titulo,desc,url in (
            ("Sugestões no menu Iniciar","Preferências de recomendações disponíveis no seu Windows.","ms-settings:personalization-start"),
            ("Dicas e boas-vindas","Controle dicas, sugestões e notificações nas opções oficiais.","ms-settings:notifications"),
            ("Instalação automática de apps sugeridos","A política de bloqueio não é suportada no Windows Pro; nenhuma alteração automática.",None),
        ):
            card=box(l,True);card.setContentsMargins(11,6,11,6);self.cartoes.append(card)
            col=QVBoxLayout();col.setSpacing(2);card.addLayout(col,1)
            t=label(titulo,"section");t.setWordWrap(True);col.addWidget(t);d=label(desc,"sub");d.setWordWrap(True);col.addWidget(d)
            if url:card.addWidget(button("Configurações do Windows",lambda u=url:self.nativo(u)))
            self.nativos.append((card.parentWidget(),titulo+" "+desc))
        self.busca.textChanged.connect(self.filtrar);self.atualizar_estado()

    def reflow(self,largura):
        """Empilha controles em telas estreitas, sem recriar ou perder escolhas."""
        for linha in (*self.controles,*self.linhas,*self.cartoes):
            itens=[linha.itemAt(i) for i in range(linha.count()) if not linha.itemAt(i).isEmpty()]
            minimo=sum(item.minimumSize().width() for item in itens)+max(0,len(itens)-1)*linha.spacing()
            margens=linha.contentsMargins()
            limite=largura-28 if linha in self.controles else largura
            horizontal=(linha not in self.linhas or largura>=760) and minimo+margens.left()+margens.right()<=limite
            linha.setDirection(QBoxLayout.LeftToRight if horizontal else QBoxLayout.TopToBottom)

    def nativo(self,url):
        """Abre somente a página oficial indicada; não simula estado de controles externos."""
        if self.ocupado:return
        try:launch(url)
        except Exception as e:self.notice.setText(str(e))

    def carregar(self):
        """Consulta sob demanda, sem gravação; preserva escolhas até descarte explícito."""
        if self.ocupado or (self.janela.busy and getattr(self.janela,"pending",("",""))[1]=="reversao"):return
        if self.pendentes():
            self.notice.setText("Descarte ou aplique as escolhas antes de atualizar.");return
        self.iniciado=True;self.executar(motor.consultar)

    def executar(self,fn,escrita=False):
        """A janela mantém o worker vivo inclusive durante navegação e fechamento."""
        self.ocupado=True;self.escrita=escrita;self.notice.setText("Aplicando…" if escrita else "Consultando…")
        self.atualizar_estado()
        self.janela.worker(fn,self.receber)

    def receber(self,r):
        """Exibe falhas parciais sem presumir aplicação efetiva no Explorer."""
        escrita=self.escrita;self.ocupado=False;self.escrita=False
        if isinstance(r,Exception):
            self.estado={};self.notice.setText(str(r))
        else:
            if escrita:
                r,ok,erros=r
                msg=f"{len(ok)} preferência(s) gravada(s). Pode ser necessário entrar novamente na sessão."
                self.notice.setText(msg+("\n"+"\n".join(erros) if erros else ""))
            else:self.notice.setText("Alterações podem exigir sair e entrar na sessão.")
            self.sid,self.estado=r
        self.repor()

    def repor(self):
        """Restaura a seleção visual para a última leitura; não grava no Windows."""
        for k,(_,chk,status,restore) in self.rows.items():
            v,prev,erro=self.estado.get(k,(None,None,"Aguardando consulta"))
            chk.blockSignals(True)
            chk.setCheckState(Qt.PartiallyChecked if v is None else Qt.Checked if v==motor.AJUSTES[k].ligado else Qt.Unchecked)
            chk.blockSignals(False)
            status.setText(erro or ("Não configurado" if v is None else "Preferência registrada: "+("ativada" if chk.isChecked() else "desativada"))+(" • reversível" if prev else ""))
            estado_visual(status,"aviso" if erro else "neutro")
            restore.setVisible(bool(prev) and not erro)
        self.atualizar_estado()

    def pendentes(self):
        """Diferencia escolha explícita de estado desconhecido (não configurado)."""
        changes={}
        for k,(_,chk,_,_) in self.rows.items():
            v,_,erro=self.estado.get(k,(None,None,""))
            if erro or k not in self.estado or chk.checkState()==Qt.PartiallyChecked:continue
            novo=motor.AJUSTES[k].ligado if chk.checkState()==Qt.Checked else 1-motor.AJUSTES[k].ligado
            if novo!=v:changes[k]=(v,novo,False)
        return changes

    def atualizar_estado(self,*_):
        """Habilita apenas ajustes consultados; mantém a revisão global e o descarte."""
        pendentes=self.pendentes()
        for k,(_,chk,status,restore) in self.rows.items():
            v,prev,erro=self.estado.get(k,(None,None,"Aguardando consulta"))
            chk.setEnabled(not self.ocupado and not erro)
            restore.setEnabled(not self.ocupado and not pendentes and bool(prev) and not erro)
            if not erro:
                status.setText("Pendente: "+("ativar" if chk.checkState()==Qt.Checked else "desativar") if k in pendentes else ("Não configurado" if v is None else "Preferência registrada: "+("ativada" if v==motor.AJUSTES[k].ligado else "desativada"))+(" • reversível" if prev else ""))
        self.apply.setEnabled(not self.ocupado and bool(pendentes))
        self.descartar.setEnabled(not self.ocupado and bool(pendentes))
        self.recomendados.setEnabled(not self.ocupado and any(a.recomendado and (self.grupo is None or self.grupo==("privacidade" if a.politica else "personalizacao")) and k in self.estado and not self.estado[k][2] for k,a in motor.AJUSTES.items()))
        self.atualizar.setEnabled(not self.ocupado and not pendentes)
        self.fallback.setVisible(self.grupo!="privacidade" and bool(self.estado) and any(self.estado.get(k,(None,None,""))[2] for k in ("tarefas","relogio","alinhamento")))
        self.apply.setText(f"Aplicar ({len(pendentes)})" if pendentes else "Aplicar alterações")
        # A consulta pode revelar novos botões de restauração: reveja a largura.
        self.reflow(max(1,self.janela.width()-279))

    def marcar(self):
        """A recomendação só altera os interruptores; nunca dispara a execução."""
        for k,a in motor.AJUSTES.items():
            if a.recomendado and (self.grupo is None or self.grupo==("privacidade" if a.politica else "personalizacao")) and self.rows[k][1].isEnabled():self.rows[k][1].setCheckState(Qt.Checked)

    def mostrar_grupo(self,grupo):
        """Apresenta apenas preferências pertinentes sem recriar o controlador."""
        self.grupo=grupo
        privacidade=grupo=="privacidade"
        self.titulo_grupo.setText("Privacidade e pesquisas" if privacidade else "Aparência e barra de tarefas")
        self.descricao.setText("Controle preferências de privacidade; não há ganho de desempenho presumido." if privacidade else "Personalize a aparência e o comportamento do Windows, sem promessa de desempenho.")
        self.filtrar(self.busca.text())
        self.atualizar_estado()

    def filtrar(self,t):
        """Combina guia e busca sem eliminar escolhas pendentes em outra guia."""
        t=t.casefold()
        for k,a in motor.AJUSTES.items():
            grupo="privacidade" if a.politica else "personalizacao"
            self.rows[k][0].setVisible((self.grupo is None or self.grupo==grupo) and t in (a.titulo+" "+a.descricao).casefold())
        visiveis=False
        for i,(widget,txt) in enumerate(self.nativos):
            grupo="personalizacao" if i==0 else "privacidade"
            visivel=(self.grupo is None or self.grupo==grupo) and t in txt.casefold()
            widget.setVisible(visivel);visiveis=visiveis or visivel
        self.titulo_nativos.setVisible(visiveis)

    def aplicar(self):
        """Revisa todas as escolhas, inclusive as ocultas pela pesquisa."""
        changes=self.pendentes()
        if changes:self.revisar(changes)

    def restaurar(self,k):
        """Restaura o valor original ou a ausência original registrada."""
        v,prev,erro=self.estado[k]
        if prev and not erro and not self.pendentes():self.revisar({k:(v,prev["original"],True)})

    def revisar(self,changes):
        """Uma confirmação para o lote; não executa durante outra manutenção."""
        if self.ocupado or self.janela.busy:
            self.notice.setText("Aguarde a manutenção atual.");return
        resumo="\n".join(motor.AJUSTES[k].titulo+": "+("restaurar original" if restore else "ativar" if v==motor.AJUSTES[k].ligado else "desativar") for k,(_,v,restore) in changes.items())
        if confirmar(self,"Aplicar as escolhas a seguir?\n\n"+resumo,"Aplicar"):
            self.executar(lambda:motor.aplicar(self.sid,changes),True)
