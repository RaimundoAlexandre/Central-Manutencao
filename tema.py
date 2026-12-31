"""Sistema visual do WinOptimus: cores semânticas e estilos compartilhados.

As duas aparências usam a mesma geometria. Nenhuma preferência de tema altera
os comandos, dados persistentes ou o protocolo de atualização.
"""
from pathlib import Path
import re

# Papéis independentes: contrastes podem ser ajustados sem alterar os widgets.
PALETAS = {
    "escuro": {
        "fundo":"#071421", "lateral":"#081826", "cartao":"#0e2538",
        "superficie":"#102b40", "alternado":"#10283c", "borda":"#254962",
        "texto":"#edf4fd", "titulo":"#f3f8ff", "secao":"#bbd9f5",
        "secundario":"#afc4d9", "desativado":"#8da1b7",
        "acento":"#83c8ff", "foco":"#66c4ff", "hover":"#1b3956",
        "selecao":"#21496d", "primario":"#0872c9", "primario_hover":"#1684dd",
        "perigo":"#943b4d", "perigo_hover":"#ac4357", "botao_texto":"#ffffff",
        "sucesso":"#7fe6b6", "aviso":"#ffd18b", "erro":"#ff9ba4", "info":"#a2d6ff",
        "trilho":"#233d54", "progresso_inicio":"#205ba9", "progresso_fim":"#237ca4",
        "grafico":"#62bcff", "fundo_grafico":"#0c1d30", "icone_fundo":"#183653",
        "icone":"#9bd1ff", "scroll":"#466885", "tooltip":"#183653",
    },
    "claro": {
        "fundo":"#f1f5fa", "lateral":"#e6eef8", "cartao":"#ffffff",
        "superficie":"#f0f5fc", "alternado":"#e9f0f8", "borda":"#b8cce2",
        "texto":"#213449", "titulo":"#102741", "secao":"#294d72",
        "secundario":"#4d6580", "desativado":"#64778d",
        "acento":"#205ea8", "foco":"#245fa8", "hover":"#e1edfb",
        "selecao":"#cce1fa", "primario":"#215fae", "primario_hover":"#194d94",
        "perigo":"#a32f43", "perigo_hover":"#8c2436", "botao_texto":"#ffffff",
        "sucesso":"#14734b", "aviso":"#845411", "erro":"#a52c3d", "info":"#215f9d",
        "trilho":"#d6e3f2", "progresso_inicio":"#8dbcef", "progresso_fim":"#a2d9ef",
        "grafico":"#2269bc", "fundo_grafico":"#e8f1fb", "icone_fundo":"#dceafb",
        "icone":"#2262a4", "scroll":"#809dbb", "tooltip":"#183653",
    },
}

# Tokens de geometria reutilizados pelos componentes Python.
ESPACO = {"pequeno":6, "medio":10, "cartao_x":14, "cartao_y":12,
          "dialogo_x":20, "dialogo_y":18, "icone":36}
_ATUAL = "escuro"
CORES = {k: PALETAS[_ATUAL][k] for k in ("sucesso","aviso","erro","info")}

# QSS comum: contraste, seleção exclusiva/múltipla, foco e desabilitado distinguíveis.
_MODELO = """
QWidget{color:@texto@;font:13px 'Segoe UI';}
QWidget#root,QWidget#page,QDialog,QMessageBox,QInputDialog,QFileDialog{background:@fundo@}
QFrame#side{background:@lateral@;border:1px solid @borda@;border-radius:8px}
QScrollArea#navScroll,QScrollArea#navScroll > QWidget,QWidget#navBody{background:@lateral@;border:none}
QFrame#card{background:@cartao@;border:1px solid @borda@;border-radius:10px}
QLabel#ilustracaoRedesign{background:transparent;border:0}
QFrame#stripe{background:@alternado@;border-radius:4px}
QLabel#heading{font-size:20px;font-weight:600;color:@titulo@}
QLabel#section{font-size:14px;font-weight:600;color:@secao@;padding-top:3px}
QLabel#success,QLabel[estado="sucesso"],QLabel#section[estado="sucesso"],QLabel#heading[estado="sucesso"],QLabel#sub[estado="sucesso"]{color:@sucesso@;font-weight:600}
QLabel#warning,QLabel[estado="aviso"],QLabel#section[estado="aviso"],QLabel#heading[estado="aviso"],QLabel#sub[estado="aviso"]{color:@aviso@;font-weight:600}
QLabel#error,QLabel[estado="erro"],QLabel#section[estado="erro"],QLabel#heading[estado="erro"],QLabel#sub[estado="erro"]{color:@erro@;font-weight:600}
QLabel#info,QLabel[estado="info"],QLabel#section[estado="info"],QLabel#heading[estado="info"],QLabel#sub[estado="info"]{color:@info@;font-weight:600}
QLabel[estado="neutro"],QLabel#section[estado="neutro"],QLabel#heading[estado="neutro"],QLabel#sub[estado="neutro"]{color:@secundario@}
QLabel#brand{font-size:16px;font-weight:600;color:@titulo@}
QLabel#metric{font-size:22px;font-weight:bold;color:@acento@}
QLabel#sub{color:@secundario@;font-size:12px}
QWidget[visualRedesign="true"] QLabel#heading{font-size:22px;font-weight:700}
QWidget[visualRedesign="true"] QLabel#section{font-size:15px;font-weight:700;color:@titulo@}
QWidget[visualRedesign="true"] QLabel#sub{font-size:13px}
QWidget[visualRedesign="true"] QLabel#metric{font-size:26px}
QWidget[visualRedesign="true"] QLabel#actionTitle{font-size:14px;font-weight:600}
QPushButton,QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox{background:@superficie@;border:1px solid @borda@;border-radius:7px;padding:6px 10px}
QPushButton:hover,QComboBox:hover{background:@hover@;border-color:@foco@}
QPushButton:pressed{background:@selecao@}
QPushButton:focus,QComboBox:focus,QLineEdit:focus,QSpinBox:focus,QDoubleSpinBox:focus,
QCheckBox:focus,QRadioButton:focus{border:1px solid @foco@}
QPushButton#danger{background:@perigo@;border:1px solid @perigo@;color:@botao_texto@;font-weight:600}
QPushButton#danger:hover{background:@perigo_hover@;border-color:@foco@}
QPushButton#action{text-align:left;padding:0;background:@cartao@;border:1px solid @borda@;border-radius:8px}
QPushButton#action:hover{background:@hover@;border-color:@foco@}
QPushButton#action:focus{border-color:@foco@}
QLabel#actionIcon{background:@icone_fundo@;border-radius:8px;border:1px solid @borda@}
QLabel#actionTitle{color:@texto@;font-weight:600;font-size:13px}
QLabel#actionDescription{color:@secundario@;font-size:11px}
QPushButton#nav{background:transparent;text-align:left;border:1px solid transparent;padding:5px 10px}
QPushButton#nav:hover,QPushButton#nav:checked{background:@selecao@;color:@texto@;border-color:@borda@}
QPushButton#nav:focus{border-color:@foco@}
QPushButton#blue{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 @primario_hover@,stop:1 @primario@);border:1px solid @primario@;color:@botao_texto@;font-weight:600}
QPushButton#blue:hover{background:@primario_hover@;border-color:@foco@}
QPushButton#blue:focus,QPushButton#danger:focus{border-color:@foco@}
QPushButton:disabled,QPushButton#blue:disabled,QPushButton#danger:disabled,QPushButton#action:disabled,
QComboBox:disabled,QLineEdit:disabled,QSpinBox:disabled,QDoubleSpinBox:disabled{color:@desativado@;background:@fundo@;border-color:@borda@}
QListWidget::item{padding:6px 5px;min-height:30px}
QProgressBar{border:0;border-radius:5px;background:@trilho@;text-align:center;min-height:8px;color:@texto@;font-weight:600}
QProgressBar::chunk{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 @progresso_inicio@,stop:1 @progresso_fim@);border-radius:5px}
QTabWidget::pane{border:0;background:@fundo@}
QTabBar::tab{background:@superficie@;border:1px solid @borda@;border-radius:7px;padding:8px 14px;margin-right:4px}
QTabBar::tab:selected{background:@selecao@;color:@texto@;border-color:@foco@}
QListWidget#appGrid{background:transparent}
QListWidget#appGrid::item{background:@cartao@;border:1px solid @borda@;border-radius:8px;padding:8px}
QListWidget#appGrid::item:hover{border-color:@foco@}
QListWidget#appGrid::item:selected{background:@selecao@;border-color:@foco@}
QPushButton#filter:checked{background:@selecao@;color:@texto@;border-color:@foco@}
QSlider::groove:horizontal{background:@trilho@;height:6px;border-radius:3px}
QSlider::handle:horizontal{background:@acento@;width:16px;margin:-5px 0;border-radius:8px}
QCheckBox,QRadioButton{spacing:8px;border:1px solid transparent}
QCheckBox::indicator,QAbstractItemView::indicator,QRadioButton::indicator{width:16px;height:16px;border:1px solid @scroll@;background:@superficie@}
QCheckBox::indicator,QAbstractItemView::indicator{border-radius:4px}
QCheckBox::indicator:checked,QAbstractItemView::indicator:checked{background:@primario@;border-color:@primario@;image:url(@check@)}
QCheckBox::indicator:indeterminate,QAbstractItemView::indicator:indeterminate{background:@primario@;border-color:@primario@;image:url(@mixed@)}
QCheckBox#interruptor::indicator{width:38px;height:20px;border:0;background:transparent;image:url(@switch_off@)}
QCheckBox#interruptor::indicator:checked{background:transparent;image:url(@switch_on@)}
QCheckBox#interruptor::indicator:indeterminate{background:transparent;image:url(@switch_unknown@)}
QCheckBox#interruptor::indicator:disabled{background:transparent}
QRadioButton::indicator{border-radius:9px}
QRadioButton::indicator:checked{background:@acento@;border:4px solid @primario@;width:10px;height:10px}
QCheckBox::indicator:disabled,QRadioButton::indicator:disabled,QAbstractItemView::indicator:disabled{border-color:@borda@;background:@trilho@}
QTableWidget,QTreeWidget,QPlainTextEdit,QAbstractItemView{background:@cartao@;alternate-background-color:@alternado@;border:none;selection-background-color:@selecao@;selection-color:@texto@}
QHeaderView::section{background:@superficie@;color:@texto@;border:none;padding:8px}
QScrollArea,QScrollArea > QWidget,QWidget#scrollBody{border:none;background:@fundo@}
QScrollBar:vertical{width:10px;background:@fundo@}
QScrollBar::handle:vertical{background:@scroll@;border-radius:5px;min-height:26px}
QToolTip{background:@tooltip@;color:@botao_texto@;border:1px solid @scroll@}
"""


# Acentos exclusivamente do painel inicial: texto/ícone, borda e início do degradê.
_ACENTOS_INICIO = {
    "escuro": {
        "azul": ("#63d9ff", "#238dd3", "#123f68"),
        "violeta": ("#c6abff", "#7565d0", "#302b62"),
        "verde": ("#75efad", "#269b7b", "#12473f"),
        "ambar": ("#ffd18a", "#a87542", "#473629"),
        "turquesa": ("#65eddf", "#218c9d", "#10434d"),
    },
    "claro": {
        "azul": ("#1767ad", "#8ab9df", "#e5f3ff"),
        "violeta": ("#6249a8", "#b4a7df", "#f0ebff"),
        "verde": ("#167751", "#8ac9b4", "#e5f7ef"),
        "ambar": ("#925916", "#d4ba93", "#fff3df"),
        "turquesa": ("#087783", "#83c4cb", "#e0f6f7"),
    },
}


def cor_inicio(acento):
    """Cor do pictograma/gráfico do Início; não modifica a paleta geral."""
    return _ACENTOS_INICIO[_ATUAL][acento][0]


def _folha_inicio(valor, icones):
    """Estilos isolados pelo atributo da página, sem alterar nenhuma geometria."""
    escuro = valor == "escuro"
    fundo, card, borda = ("#071521", "#0c2538", "#254863") if escuro else ("#edf5ff", "#ffffff", "#a8c9e8")
    brilho = "#12334b" if escuro else "#e0efff"
    ultimo = "#091d2c" if escuro else "#f7fbff"
    hover = "#1d527f" if escuro else "#dcecff"
    foco = PALETAS[valor]["foco"]
    raiz = 'QWidget[visualInicio="true"]'
    onda = ""  # A arte original é um recurso local de tamanho controlado.
    css = f"""
{raiz}{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {fundo},stop:1 {ultimo})}}
{raiz} QFrame#card[blocoInicio="true"]{{background:qlineargradient(x1:0,y1:0,x2:.9,y2:1,stop:0 {brilho},stop:.65 {card},stop:1 {card});border:1px solid {borda};border-radius:8px}}
{raiz} QFrame#card[boasVindas="true"]{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {brilho},stop:.52 {card},stop:1 {ultimo});{onda}border:1px solid {borda};border-radius:8px}}
{raiz} QFrame#card[telemetria="true"]{{background:qlineargradient(x1:0,y1:0,x2:.85,y2:1,stop:0 {brilho},stop:.6 {card},stop:1 {card});border:1px solid {borda};border-radius:8px}}
{raiz} QLabel#heading{{color:{PALETAS[valor]["titulo"]};font-weight:700}}
{raiz} QLabel[tituloInicio="true"]{{color:{PALETAS[valor]["titulo"]};font-weight:700}}
{raiz} QPushButton#action{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {brilho},stop:.65 {card},stop:1 {card});border:1px solid {borda};border-radius:8px}}
{raiz} QPushButton#action:hover{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {hover},stop:1 {card});border-color:{foco}}}
{raiz} QPushButton#action:pressed{{background:{hover};border-color:{foco}}}
{raiz} QPushButton#action:focus{{border-color:{foco}}}
{raiz} QPushButton#action:disabled{{background:{fundo};border-color:{PALETAS[valor]["borda"]};color:{PALETAS[valor]["desativado"]}}}
{raiz} QStackedWidget{{background:transparent}}
"""
    for acento, (cor, contorno, tom_inicial) in _ACENTOS_INICIO[valor].items():
        css += f"""
{raiz} QPushButton#action[acentoInicio="{acento}"]:enabled{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {tom_inicial},stop:.5 {card},stop:1 {ultimo});border-color:{contorno}}}
{raiz} QPushButton#action[acentoInicio="{acento}"]:enabled:hover{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {tom_inicial},stop:1 {hover});border-color:{cor}}}
{raiz} QPushButton#action[acentoInicio="{acento}"]:enabled:pressed{{background:{hover};border-color:{cor}}}
{raiz} QPushButton#action[acentoInicio="{acento}"]:enabled:focus{{border-color:{foco}}}
{raiz} QLabel#actionIcon[acentoInicio="{acento}"]{{background:qradialgradient(cx:.5,cy:.4,radius:.76,stop:0 {tom_inicial},stop:1 {card});border:1px solid {contorno};border-radius:8px}}
{raiz} QLabel#metric[acentoInicio="{acento}"]{{color:{cor}}}
"""
    return css


# Acabamento da barra lateral: somente pintura, sem alterar a geometria.
def _folha_lateral(valor):
    escuro = valor == "escuro"
    fundo, meio, base = ("#06131f", "#081a29", "#0b2031") if escuro else ("#f5f9ff", "#e7f0fb", "#d3e5f8")
    borda, marca = ("#254863", "#63d9ff") if escuro else ("#a8c9e8", "#1767ad")
    inicio, fim = ("#087fe2", "#07326a") if escuro else ("#d2e9ff", "#b8d7f8")
    texto = "#ffffff" if escuro else "#153f70"
    contorno = "#29baff" if escuro else "#528dc8"
    hover = "#123b60" if escuro else "#dcecff"
    foco = PALETAS[valor]["foco"]
    return f"""
QFrame#side{{background:qlineargradient(x1:0,y1:0,x2:.55,y2:1,stop:0 {fundo},stop:.72 {meio},stop:1 {base});border-color:{borda}}}
QFrame#side QScrollArea#navScroll,QFrame#side QScrollArea#navScroll > QWidget,QFrame#side QWidget#navBody{{background:transparent;border:none}}
QFrame#side QLabel#brand{{color:{marca}}}
QFrame#side QPushButton#nav{{background:transparent;border-color:transparent}}
QFrame#side QPushButton#nav:hover{{background:{hover};border-color:{borda}}}
QFrame#side QPushButton#nav:checked{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {inicio},stop:1 {fim});border-color:{contorno};color:{texto}}}
QFrame#side QPushButton#nav:checked:hover{{border-color:{foco}}}
QFrame#side QPushButton#nav:focus{{border-color:{foco}}}
QFrame#side QPushButton#nav:disabled{{color:{PALETAS[valor]["desativado"]};background:transparent;border-color:transparent}}
"""


def _folha_programas(valor, icones):
    """Acabamento exclusivo da página Programas, baseado na referência aprovada."""
    escuro=valor=="escuro"
    raiz='QWidget[visualProgramas="true"]'
    fundo,cartao,borda,cab=("#071827","#0e2638","#254962","#133752") if escuro else ("#f1f7ff","#ffffff","#a8c9e8","#dceeff")
    css=f"""
{raiz} QFrame#card[cabProgramas="true"]{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {cab},stop:1 {fundo});border:1px solid {borda};border-radius:8px}}
{raiz} QTabWidget::pane{{background:{fundo};border:1px solid {borda};border-radius:8px}}
{raiz} QTabBar::tab{{padding:7px 9px;border:1px solid {borda};background:{cartao}}}
{raiz} QTabBar::tab:selected{{background:{PALETAS[valor]["primario"] if escuro else PALETAS[valor]["selecao"]};border-color:{PALETAS[valor]["foco"]};font-weight:600}}
{raiz} QHeaderView::section{{background:{cab};border:0;padding:5px;color:{PALETAS[valor]["texto"]};font-weight:600}}
{raiz} QTableWidget{{background:{fundo};alternate-background-color:{cartao};border:1px solid {borda};border-radius:6px}}
"""
    for nome,(cor,contorno,inicio) in _ACENTOS_INICIO[valor].items():
        css+=f"""
{raiz} QFrame#card[acentoProgramas="{nome}"]{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {inicio},stop:1 {fundo});border:1px solid {contorno};border-radius:8px}}
{raiz} QLabel#metric[acentoProgramas="{nome}"]{{color:{cor}}}
"""
    return css


def _folha_modernizada(valor):
    """Reutiliza a identidade azul/grafite em páginas novas e diálogos, sem vazar para as aprovadas."""
    p=PALETAS[valor]
    escuro=valor=="escuro"
    brilho,card,fundo,borda,cab=("#112f45","#0d2436","#0a1d2c","#24475f","#123853") if escuro else ("#e7f2ff","#ffffff","#f0f6fd","#b4cee5","#dceeff")
    raiz='QWidget[visualModerno="true"]'
    grad=f"qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {brilho},stop:.65 {card},stop:1 {card})"
    return f"""
{raiz} QFrame#card{{background:{grad};border:1px solid {borda};border-radius:8px}}
{raiz} QFrame#cabecalhoModerno{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {cab},stop:1 {fundo});border:1px solid {borda};border-radius:8px}}
{raiz} QPushButton#action:enabled{{background:{grad};border:1px solid {borda};border-radius:9px}}
{raiz} QPushButton#action:enabled:hover{{background:{p["hover"]};border-color:{p["foco"]}}}
{raiz} QPushButton#action:enabled:pressed{{background:{p["selecao"]};border-color:{p["foco"]}}}
{raiz} QPushButton#action:enabled:focus{{border-color:{p["foco"]}}}
{raiz} QLabel#actionIcon{{background:{cab};border:1px solid {borda};border-radius:8px}}
{raiz} QTabWidget::pane{{background:{fundo};border:1px solid {borda};border-radius:8px}}
{raiz} QTabBar::tab{{background:{card};border:1px solid {borda};padding:7px 9px}}
{raiz} QTabBar::tab:selected{{background:{p["selecao"] if not escuro else p["primario"]};border-color:{p["foco"]};font-weight:600}}
{raiz} QHeaderView::section{{background:{cab};border:0;padding:5px;font-weight:600}}
{raiz} QTableWidget,{raiz} QTreeWidget,{raiz} QListWidget,{raiz} QPlainTextEdit{{background:{fundo};alternate-background-color:{card};border:1px solid {borda};border-radius:7px}}
{raiz} QScrollArea#conteudoModerno{{background:transparent;border:0}}
"""


# Níveis distintos, sem tratar uma revisão como ameaça confirmada.
RISCOS_PROTECAO = {
    "escuro":{"Confirmado":("#ff9ba4","#35202c"),"Alto":("#ffba79","#38291e"),
              "Atenção":("#ffe08c","#34301b"),"Revisão":("#a2d6ff","#15334d")},
    "claro":{"Confirmado":("#9b243a","#fce5e9"),"Alto":("#994b16","#ffecd9"),
             "Atenção":("#775406","#fff3cd"),"Revisão":("#205f9d","#dfedff")},
}

def _folha_protecao(valor):
    p=PALETAS[valor];raiz='QWidget[visualProtecao="true"]'
    regras=[f"""
{raiz} QFrame#detalheProtecao{{background:{p['cartao']};border:1px solid {p['borda']};border-radius:8px}}
{raiz} QFrame#detalheProtecao QPlainTextEdit{{background:transparent;border:0;padding:0}}
{raiz} QPushButton#cartaoRisco{{padding:0;border-radius:9px}}
{raiz} QLabel#numeroRisco{{font-size:22px;font-weight:700;background:transparent}}
{raiz} QLabel#nomeRisco{{font-size:13px;font-weight:600;background:transparent}}
"""]
    for nivel,(cor,fundo) in RISCOS_PROTECAO[valor].items():
        sel=f'{raiz} QPushButton#cartaoRisco[nivel="{nivel}"]'
        regras.append(f"""
{sel}{{background:{fundo};border:1px solid {p['borda']}}}
{sel}:hover,{sel}:focus{{border:1px solid {cor}}}
{sel}:checked{{border:2px solid {cor}}}
{sel} QLabel{{color:{cor}}}
""")
    return "".join(regras)

def _folha_refinamento(valor):
    """Acabamento compartilhado: bordas iluminadas e contraste por plano.

    Não modifica estilo de diálogos avulsos nem tamanho mínimo dos controles.
    """
    escuro=valor=="escuro"
    p=PALETAS[valor]
    topo,meio,base,borda,realce=(
        ("#1b405e","#0d293e","#071a29","#315773","#5385a6") if escuro else
        ("#e2f0ff","#f8fbff","#edf5fc","#aecae2","#739fc8")
    )
    azul1,azul2=("#1389eb","#064b9c") if escuro else ("#317ed0","#1d55a0")
    r='QWidget[visualRedesign="true"]'
    grad=f"qlineargradient(x1:0,y1:0,x2:.24,y2:1,stop:0 {topo},stop:.16 {meio},stop:1 {base})"
    azul=f"qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {azul1},stop:1 {azul2})"
    css=f"""
{r} QFrame#card,{r} QPushButton#action:enabled{{
    background:{grad};border:1px solid {borda};border-top-color:{realce};border-radius:9px}}
{r} QLabel#heading{{color:{p['titulo']};font-weight:700}}
{r} QLabel#section{{font-weight:700;color:{p['titulo']};padding-top:0}}
{r} QLabel#sub{{color:{p['secundario']}}}
{r} QLabel#metric{{font-weight:700;color:{p['titulo']}}}
{r} QLabel#metric[valorTelemetria="true"]{{color:{p['titulo']};font-size:25px;font-weight:700}}
{r} QFrame#card[telemetria="true"]{{background:qradialgradient(cx:.10,cy:.12,radius:1.08,stop:0 {topo},stop:.42 {meio},stop:1 {base});border:1px solid {borda};border-top-color:{realce};border-radius:10px}}
{r} QPushButton#action[acaoSetor="true"]:enabled{{background:{grad};border-top-color:{realce};border-radius:9px}}
{r} QPushButton#action[acaoSetor="true"]:enabled:hover{{background:{p['hover']};border-color:{p['foco']}}}
{r} QPushButton#action[acaoSetor="true"]:enabled:focus{{border-color:{p['foco']}}}
{r} QLabel#resultadoPendencia{{color:{p['titulo']};font-weight:600;padding:4px}}
{r} QLabel#actionIcon{{background:qradialgradient(cx:.42,cy:.34,radius:.86,stop:0 {topo},stop:1 {base});border:1px solid {borda};border-radius:9px}}
{r} QFrame#card[heroRedesign="true"]{{background:qlineargradient(x1:0,y1:0,x2:.8,y2:1,stop:0 {topo},stop:.48 {meio},stop:1 {base});border:1px solid {borda};border-top-color:{realce};border-radius:10px}}
{r} QPushButton#action:enabled:hover{{background:{p['hover']};border-color:{p['foco']}}}
{r} QPushButton#action:enabled:pressed{{background:{p['selecao']};border-color:{p['foco']}}}
{r} QPushButton#action:enabled:focus{{border-color:{p['foco']}}}
{r} QPushButton#blue:enabled,{r} QTabBar::tab:selected{{background:{azul};border:1px solid {azul1};color:white;font-weight:700}}
{r} QPushButton#blue:enabled:hover{{background:{azul1};border-color:{p['foco']}}}
{r} QPushButton#blue:enabled:focus{{border-color:{p['foco']}}}
{r} QTabBar::tab:!selected{{background:{grad};border-color:{borda};color:{p['texto']}}}
{r} QHeaderView::section{{background:{azul if escuro else topo};color:{'#ffffff' if escuro else p['texto']};font-weight:600}}
{r} QWidget[medidaRede="true"]{{background:{grad};border:1px solid {borda};border-radius:8px}}
{r} QFrame#card[linhaCompacta="true"]{{background:{grad};border:1px solid {borda};border-top-color:{realce};border-radius:7px}}
"""
    for acento,(cor,contorno,inicio) in _ACENTOS_INICIO[valor].items():
        css+=f"""
{r} QFrame#card[acentoProgramas="{acento}"]{{background:qlineargradient(x1:0,y1:0,x2:.9,y2:1,stop:0 {inicio},stop:.6 {meio},stop:1 {base});border:1px solid {contorno};border-radius:9px}}
{r} QLabel#metric[acentoProgramas="{acento}"],{r} QLabel#metric[acentoInicio="{acento}"]{{color:{cor}}}
{r} QLabel#actionIcon[acentoInicio="{acento}"]{{background:qradialgradient(cx:.4,cy:.4,radius:.85,stop:0 {inicio},stop:1 {base});border:1px solid {contorno};border-radius:8px}}
"""
    # A cor do estado deve prevalecer sobre a hierarquia tipográfica.
    for estado in ("sucesso","aviso","erro","info","neutro"):
        cor=p["secundario" if estado=="neutro" else estado]
        css+=f'{r} QLabel[estado="{estado}"],{r} QLabel#section[estado="{estado}"],{r} QLabel#heading[estado="{estado}"],{r} QLabel#sub[estado="{estado}"]{{color:{cor}}}\n'
    return css


def folha(valor):
    """Gera CSS a partir de tokens; recursos locais também funcionam empacotados."""
    if valor not in PALETAS:
        raise ValueError("Tema inválido.")
    icones = Path(__file__).resolve().parent / "icones"
    tokens = dict(PALETAS[valor], check='"'+(icones/"check.svg").as_posix()+'"',
                  mixed='"'+(icones/"mixed.svg").as_posix()+'"',
                  **{k:'"'+(icones/(k+".svg")).as_posix()+'"' for k in ("switch_off","switch_on","switch_unknown")})
    return re.sub(r"@([a-z_]+)@", lambda m: tokens[m.group(1)], _MODELO) + _folha_inicio(valor, icones) + _folha_lateral(valor) + _folha_modernizada(valor) + _folha_programas(valor, icones) + _folha_protecao(valor) + _folha_refinamento(valor)


STYLE = folha("escuro")  # API legada dos testes e do ponto de entrada.


def tom(papel):
    """Obtém uma cor do tema ativo inclusive para gráficos desenhados à mão."""
    return PALETAS[_ATUAL][papel]


def tema_atual():
    """Retorna a aparência aplicada, sem ler o disco durante a pintura."""
    return _ATUAL


def estado_visual(widget, papel):
    """Atualiza apenas a apresentação; a propriedade responde a mudanças de tema."""
    if papel not in (*CORES, "neutro"):
        raise ValueError("Estado visual inválido.")
    widget.setProperty("estado", papel)
    estilo = widget.style()
    estilo.unpolish(widget)
    estilo.polish(widget)
    widget.update()


def ler_tema():
    """Mantém preferência independente dos arquivos do atualizador."""
    from sistema import DATA
    try:
        valor = (DATA/"tema.txt").read_text(encoding="utf8").strip()
    except OSError:
        valor = "escuro"
    return valor if valor in PALETAS else "escuro"


def aplicar_tema(app, valor):
    """Aplica paleta Qt e QSS sem recriar páginas ou alterar seleção/estado."""
    from PySide6.QtGui import QPalette, QColor
    global _ATUAL
    css = folha(valor)
    _ATUAL = valor
    CORES.update({k: tom(k) for k in CORES})
    paleta = QPalette()
    for role, papel in (
        (QPalette.Window,"fundo"),(QPalette.WindowText,"texto"),
        (QPalette.Base,"cartao"),(QPalette.AlternateBase,"alternado"),
        (QPalette.Text,"texto"),(QPalette.Button,"superficie"),
        (QPalette.ButtonText,"texto"),(QPalette.Highlight,"selecao"),
        (QPalette.HighlightedText,"texto"),(QPalette.PlaceholderText,"secundario"),
        (QPalette.ToolTipBase,"tooltip"),(QPalette.ToolTipText,"botao_texto"),
    ):
        paleta.setColor(role, QColor(tom(papel)))
    for role in (QPalette.WindowText,QPalette.Text,QPalette.ButtonText):
        paleta.setColor(QPalette.Disabled, role, QColor(tom("desativado")))
    app.setPalette(paleta)
    app.setStyleSheet(css)


def salvar_tema(valor):
    """Salva atomicamente somente um valor permitido."""
    from PySide6.QtCore import QSaveFile, QIODevice
    from sistema import DATA
    if valor not in PALETAS:
        raise ValueError("Tema inválido.")
    DATA.mkdir(parents=True,exist_ok=True)
    f=QSaveFile(str(DATA/"tema.txt"));raw=valor.encode("ascii")
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():
        raise OSError("Não foi possível salvar o tema.")
