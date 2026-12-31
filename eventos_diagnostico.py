"""Diagnóstico do registro selecionado, sem interpretar mensagens localizadas como comandos."""
from consultas_windows import consultar
from sistema import ps

# Um registro de encerramento inesperado não confirma que o serviço continua parado.
# Permite iniciar somente serviços conhecidos, automáticos e com dependências em execução.
SERVICOS_REPARAVEIS = frozenset(("Spooler", "Audiosrv", "AudioEndpointBuilder"))


def verificar_evento(evento):
    """Retorna (estado, explicação, alvo reparável ou None), sem alterar o Windows."""
    origem, codigo = evento.get("ProviderName"), evento.get("Id")
    if origem == "Service Control Manager" and codigo in (7031, 7034):
        alvo = evento.get("ServiceTarget")
        if not isinstance(alvo, str) or not alvo.strip():
            return "Inconclusivo", "O evento não identifica um serviço de forma segura.", None
        candidatos = [s for s in consultar("Serviços")
                      if any(isinstance(s.get(k), str) and s[k].casefold() == alvo.casefold()
                             for k in ("Name", "DisplayName"))]
        if len(candidatos) != 1:
            return "Inconclusivo", "Serviço ausente ou identificação ambígua.", None
        s = candidatos[0]
        nome, estado, inicio = s.get("Name"), s.get("State"), s.get("StartMode")
        if estado == "Running":
            return "Em funcionamento", f"{nome} está em execução. O evento é histórico.", None
        if estado == "Stopped" and inicio == "Auto" and nome in SERVICOS_REPARAVEIS:
            return "Falha atual", f"{nome} está parado e configurado como automático.", nome
        return "Revisão necessária", f"{nome}: {estado or 'estado desconhecido'}. Não há correção automática segura.", None
    if origem == "Microsoft-Windows-Kernel-Power" and codigo == 41:
        dica = "O Windows registrou um desligamento inesperado. Investigue energia, travamentos e relatórios de falha; o evento não identifica a causa."
    elif origem in ("Ntfs", "Microsoft-Windows-Ntfs") and codigo in (55, 98):
        dica = "Identifique o volume citado, faça backup e use Verificar disco apenas na unidade afetada."
    elif origem == "Microsoft-Windows-WindowsUpdateClient" and codigo == 20:
        dica = "Consulte Windows Update e o histórico do KB. O evento isolado não comprova uma falha atual."
    else:
        dica = "Não há diagnóstico automático específico para este evento. Consulte origem e descrição; nenhum reparo será executado."
    return "Revisão manual", dica, None


def corrigir_evento(evento, alvo):
    """Revalida o serviço confirmado; inicia somente esse alvo e consulta seu estado final.

    Nunca modifica o tipo de inicialização, reinicia outros serviços ou limpa os registros.
    O estado Running confirma atividade no momento da consulta, não a causa raiz.
    """
    estado, detalhe, atual = verificar_evento(evento)
    if alvo not in SERVICOS_REPARAVEIS or atual != alvo:
        return "Sem alteração", detalhe, None

    # O único valor interpolado pertence à lista fixa acima; nada vem do texto do evento.
    # Confere estado/configuração e dependências na mesma sessão que inicia o serviço.
    script = """
    $nome='__ALVO__'
    $c=Get-CimInstance Win32_Service -Filter "Name='$nome'"
    $s=Get-Service -Name $nome
    if($c.StartMode -ne 'Auto' -or $s.Status.ToString() -ne 'Stopped') { 'SemAlteracao'; return }
    if(@($s.ServicesDependedOn | Where-Object {$_.Status.ToString() -ne 'Running'}).Count -gt 0) {
        'Dependencias'; return
    }
    Start-Service -InputObject $s
    $s.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running, [TimeSpan]::FromSeconds(15))
    'Iniciado'
    """.replace("__ALVO__", alvo)
    retorno = ps(script, 45).strip()
    if retorno == "Dependencias":
        return "Não corrigido", "Há dependências paradas. Nenhum serviço foi iniciado.", None
    if retorno == "SemAlteracao":
        return "Sem alteração", "O estado ou a configuração mudou desde a verificação.", None
    if retorno != "Iniciado":
        return "Inconclusivo", "O Windows não confirmou a operação.", None
    estado, detalhe, _ = verificar_evento(evento)
    if estado == "Em funcionamento":
        return "Corrigido", f"{alvo} está em execução após a intervenção. A causa do encerramento não foi determinada.", None
    return "Não confirmado", detalhe, None
