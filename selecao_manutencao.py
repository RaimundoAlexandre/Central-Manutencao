"""Seleção visual das verificações já existentes, sem iniciar comandos."""
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QGridLayout,QCheckBox
from componentes import painel,cartao_grade,button,label

ICONES={"Diagnosticar rede":"network","Saúde dos discos":"disk",
        "Verificar integridade":"shield","Verificar disco":"search"}

class TelaManutencao(QDialog):
    """Quatro cartões e uma revisão posterior; nenhuma operação automática."""
    def __init__(self,parent,registros):
        super().__init__(parent);self.setWindowTitle("Manutenção personalizada");self.resize(840,465)
        l=QVBoxLayout(self);l.setContentsMargins(18,16,18,16);l.setSpacing(10)
        painel(l,"Manutenção personalizada","Selecione as operações que deseja executar.","repair")
        grid=QGridLayout();grid.setSpacing(10);l.addLayout(grid,1);self.checks={}
        for i,(_,nome,chave,descricao) in enumerate(registros):
            card=cartao_grade(grid,i,nome,ICONES.get(chave,"repair"))
            sub=label(descricao,"sub");sub.setWordWrap(True);card.addWidget(sub,1)
            chk=QCheckBox("Selecionar operação");card.addWidget(chk);self.checks[chave]=chk
            chk.toggled.connect(self.estado)
        l.addWidget(label("Execução sequencial • Cada verificação será executada após a revisão.","sub"))
        row=QHBoxLayout();l.addLayout(row);self.count=label("","sub");row.addWidget(self.count,1)
        self.todos=button("Selecionar todos",self.alternar);row.addWidget(self.todos)
        row=QHBoxLayout();l.addLayout(row);self.limpar=button("Limpar seleção",lambda:self.marcar(False));row.addWidget(self.limpar)
        row.addStretch();self.revisar=button("Revisar seleção (0)",self.accept,style="blue");row.addWidget(self.revisar)
        row.addWidget(button("Cancelar",self.reject));self.estado()

    def selecionados(self):
        return [k for k,c in self.checks.items() if c.isChecked()]

    def estado(self,*_):
        n=len(self.selecionados());total=len(self.checks)
        self.count.setText(f"{n} de {total} operações selecionadas")
        self.revisar.setEnabled(n>0);self.revisar.setText(f"Revisar seleção ({n})")
        self.limpar.setEnabled(n>0);self.todos.setText("Desmarcar todos" if n==total else "Selecionar todos")

    def marcar(self,valor):
        for c in self.checks.values():c.setChecked(valor)

    def alternar(self):
        self.marcar(len(self.selecionados())!=len(self.checks))
