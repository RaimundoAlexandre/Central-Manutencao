"""Preferências reversíveis da conta atual; sem execução automática nem tweaks de serviços."""
import json
import sys
from dataclasses import dataclass
from incremental import atomic

ADVANCED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
EXPLORER = r"Software\Policies\Microsoft\Windows\Explorer"

@dataclass(frozen=True)
class Ajuste:
    titulo: str
    descricao: str
    chave: str
    valor: str
    ligado: int
    build: int
    recomendado: bool = False
    politica: bool = False

# Preferências do Explorer são detalhes de implementação, não uma API garantida.
# Não se força reinício do Explorer nem se altera hardware/serviços/segurança.
AJUSTES = {
    "tarefas": Ajuste("Ocultar Visão de Tarefas", "Oculta o botão; Win + Tab continua disponível.", ADVANCED, "ShowTaskViewButton", 0, 22000),
    "relogio": Ajuste("Mostrar segundos no relógio", "Personalização; pode aumentar o consumo de energia.", ADVANCED, "ShowSecondsInSystemClock", 1, 22631),
    "alinhamento": Ajuste("Alinhar barra de tarefas à esquerda", "Muda a posição dos botões, sem ganho de desempenho.", ADVANCED, "TaskbarAl", 0, 22000),
    "pesquisa": Ajuste("Não guardar pesquisas do Explorador", "Desativa sugestões baseadas em pesquisas anteriores no Explorador.", EXPLORER, "DisableSearchBoxSuggestions", 1, 22000, True, True),
}

def contexto():
    """Confirma a identidade interativa e limita políticas a PCs pessoais compatíveis."""
    from apps_nativos import conta
    from politicas import verificar_pc
    sid = conta()
    build = sys.getwindowsversion().build
    try:
        verificar_pc()
        politica = True
    except Exception:
        politica = False
    return sid, build, politica

def caminho(sid):
    """Mantém a reversão separada por conta, fora da geração atualizável."""
    from sistema import DATA
    return DATA / ("otimizacoes-" + sid + ".json")

def permitido(valor):
    """Aceita somente os dois DWORDs previstos ou ausência original."""
    return valor is None or type(valor) is int and valor in (0, 1)

def diario(path):
    """Rejeita dados corrompidos ou campos fora da lista fechada."""
    try:
        dados = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(dados,dict) or any(
        k not in AJUSTES or not isinstance(v,dict) or set(v)!={"original","aplicado"}
        or not all(permitido(x) for x in v.values()) for k,v in dados.items()
    ):
        raise ValueError("Registro de reversão inválido; alterações bloqueadas.")
    return dados

def salvar(path,dados):
    """Grava o histórico de reversão antes de alterar uma preferência."""
    path.parent.mkdir(parents=True,exist_ok=True)
    atomic(path,json.dumps(dados,ensure_ascii=False).encode("utf-8"))

def ler(k):
    """Lê apenas valores conhecidos no perfil do usuário."""
    import winreg as reg
    a=AJUSTES[k]
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER,a.chave,0,reg.KEY_READ) as h:
            v,t=reg.QueryValueEx(h,a.valor)
    except FileNotFoundError:
        return None
    if t!=reg.REG_DWORD or type(v) is not int or not permitido(v):
        raise ValueError("Valor não reconhecido; configuração preservada.")
    return v

def gravar(k,v):
    """Grava ou remove exclusivamente a preferência selecionada e verifica a leitura."""
    import winreg as reg
    if not permitido(v):raise ValueError("Valor inválido.")
    a=AJUSTES[k]
    if v is None:
        try:
            with reg.OpenKey(reg.HKEY_CURRENT_USER,a.chave,0,reg.KEY_SET_VALUE) as h:
                reg.DeleteValue(h,a.valor);reg.FlushKey(h)
        except FileNotFoundError:pass
    else:
        with reg.CreateKeyEx(reg.HKEY_CURRENT_USER,a.chave,0,reg.KEY_SET_VALUE) as h:
            reg.SetValueEx(h,a.valor,0,reg.REG_DWORD,v);reg.FlushKey(h)
    if ler(k)!=v:raise OSError("Não foi possível verificar a gravação.")

def disponibilidade(k,ctx):
    """Não usa chaves de versões antigas nem contorna políticas organizacionais."""
    _,build,politica=ctx
    a=AJUSTES[k]
    if build<a.build:return "Não disponível nesta versão do Windows."
    if a.politica and not politica:return "Política indisponível para esta edição ou computador gerenciado."
    return None

def consultar(ctx=None):
    """Retorna a leitura real, disponibilidade, original salvo e eventual motivo de bloqueio."""
    ctx=contexto() if ctx is None else ctx
    prev=diario(caminho(ctx[0]))
    result={}
    for k in AJUSTES:
        try:
            erro=disponibilidade(k,ctx)
            if erro:raise ValueError(erro)
            atual=ler(k);anterior=prev.get(k)
            if anterior and atual!=anterior["aplicado"]:
                raise ValueError("Alterada externamente; edição bloqueada.")
            # Uma política preexistente pode pertencer a outro administrador.
            if AJUSTES[k].politica and atual is not None and not anterior:
                raise ValueError("Política preexistente; mantida sem alteração.")
            result[k]=(atual,anterior,None)
        except Exception as e:result[k]=(None,None,str(e))
    return ctx[0],result

def aplicar(sid,mudancas):
    """Aplica escolhas (valor lido, novo valor, restaurar), com revisão e diário por item.

    Conflitos externos impedem sobrescrita; falhas não autorizam repetir outros itens.
    O diário antecipado também permite detectar uma interrupção sem adivinhar o estado.
    """
    ctx=contexto()
    if sid!=ctx[0]:raise RuntimeError("A conta interativa mudou; consulte novamente.")
    path=caminho(sid)
    dados=diario(path)
    erros=[];ok=[]
    for k,(esperado,novo,restaurar) in mudancas.items():
        try:
            if k not in AJUSTES or not permitido(esperado) or not permitido(novo):
                raise ValueError("Escolha inválida.")
            erro=disponibilidade(k,ctx)
            if erro:raise ValueError(erro)
            atual=ler(k);prev=dados.get(k)
            if atual!=esperado or prev and atual!=prev["aplicado"]:
                raise ValueError("A configuração mudou; atualize a lista.")
            if AJUSTES[k].politica and atual is not None and not prev:
                raise ValueError("Política preexistente; mantida sem alteração.")
            if restaurar:
                if not prev or novo!=prev["original"]:raise ValueError("Original não confirmado.")
            elif novo is None:raise ValueError("Selecione ativar ou desativar.")
            anterior=dict(dados)
            # Mesmo na restauração, o diário permanece válido se o programa for interrompido.
            dados[k]={"original":prev["original"] if prev else atual,"aplicado":novo}
            salvar(path,dados)
            try:
                if ler(k)!=atual:raise ValueError("A configuração mudou durante a revisão.")
                gravar(k,novo)
            except Exception:
                # Só desfaz o diário quando ainda há a leitura original confirmada;
                # se a gravação foi parcial ou há um conflito, preserva a evidência.
                if ler(k)==atual:
                    salvar(path,anterior);dados=anterior
                raise
            if restaurar:
                dados.pop(k);salvar(path,dados)
            ok.append(k)
        except Exception as e:
            erros.append((AJUSTES[k].titulo if k in AJUSTES else "Ajuste desconhecido")+": "+str(e))
            # Releitura antes de prosseguir; nunca usa um diário apenas em memória.
            dados=diario(path)
    return consultar(ctx),ok,erros
