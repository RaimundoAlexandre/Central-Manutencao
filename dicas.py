DICAS = dict(
    line.split("|", 1)
    for line in """Hardware|Exibe o inventário e permite copiar ou exportar os dados.
Verificar SFC|SFC: confere os arquivos protegidos sem repará-los.
Reparar SFC|SFC: verifica e tenta restaurar arquivos protegidos do Windows.
Verificar DISM|DISM: procura corrupção na imagem do Windows.
Reparar DISM|DISM: verifica a imagem e tenta reparar danos corrigíveis.
Verificar disco|Executa uma verificação online da unidade do sistema.
Memória RAM|Abre o diagnóstico de memória com opção de reiniciar.
Confiabilidade|Mostra falhas e eventos de estabilidade ao longo do tempo.
Eventos|Consulta registros do Windows e dos aplicativos.
Informações do sistema|Abre o resumo de hardware, BIOS e software no MSInfo32.
DirectX • diagnóstico|Verifica DirectX, vídeo, áudio e drivers.
Ativação|Consulta o prazo de ativação do Windows.
Segurança|Consulta antivírus, firewall e ameaças; permite iniciar verificações e atualizar definições.
Verificação rápida|Solicita uma análise rápida pelo Microsoft Defender.
Ponto de restauração|Solicita uma cópia das configurações protegidas do sistema.
Versão do Windows|Mostra edição, versão e compilação pelo winver.
Arquivos temporários|Abre Armazenamento para escolher arquivos a excluir.
Pasta temporária|Abre os temporários da conta em execução.
Temporários Windows|Abre a pasta temporária do sistema.
Pasta Prefetch|Abre os dados de inicialização para inspeção, sem excluir arquivos.
Limpeza de disco|Escolha uma unidade e as categorias de arquivos a limpar.
Esvaziar lixeira|Exclui permanentemente o conteúdo da Lixeira após confirmação.
Cache da Store|Limpa o cache local da Microsoft Store sem abrir ou redefinir o aplicativo.
Inicialização|Consulta os aplicativos registrados para iniciar com o Windows.
Planos de energia|Consulta e troca o plano ativo ou abre os ajustes avançados.
Tela e suspensão|Define os tempos de suspensão e desligamento da tela.
Diagnóstico energético|Analisa o consumo por cerca de um minuto e gera um relatório HTML.
Modo de Jogo|Abre o controle de prioridade de jogos do Windows.
Xbox Game Bar|Abre as opções da barra de jogos.
Gráficos e HAGS|Ajusta a preferência de GPU e o agendamento quando disponível.
Hibernação|Ativa ou desativa a hibernação. Pode afetar a Inicialização Rápida.
Adaptadores de rede|Consulta os adaptadores, velocidade, estado e endereço MAC.
Informações de rede|Exibe IP, MAC, DNS e dados de cada interface; exportação opcional.
Políticas de grupo|Gerencia políticas locais de atualizações, banda e horário ativo. Também oferece acesso ao editor completo.
Estatísticas|Consulta contadores de tráfego e erros por adaptador.
Limpar cache DNS|Descarta resoluções de nomes armazenadas localmente.
Ping|Testa o tempo de resposta e a perda de pacotes de um destino.
Rotas de rede|Consulta a tabela de rotas e rastreia saltos até um destino.
Conexões ativas|Mostra portas, conexões e identificadores de processos.
Propriedades avançadas|Consulta e ajusta duplex, Jumbo e buffers permitidos pelo driver.
Gerenciador de tarefas|Examina processos em execução e uso de recursos.
Dispositivos|Consulta hardware e estado dos dispositivos presentes.
Recursos|Exibe processos, memória, disco e rede em detalhe.
Serviços|Consulta estado e modo de inicialização dos serviços.
Agendador|Consulta tarefas programadas e seus estados.
Windows Update|Consulta correções registradas; opções avançadas ficam no Windows.
Recursos opcionais|Consulta o estado dos componentes opcionais.
Agendar desligamento|Programa o desligamento após o número de minutos escolhido.
Cancelar desligamento|Cancela o desligamento pendente do Windows.
3DP Chip|Abre a ferramenta local ou oferece o download oficial.
Instalador DirectX|Abre o instalador local ou oferece o download oficial da Microsoft.
Painel de Controle|Abre a central clássica de configurações.
Propriedades do sistema|Acessa memória virtual, variáveis de ambiente e nome do PC.
Som|Consulta os dispositivos de áudio e seus estados.
Desinstalar programas|Abre a lista clássica para alterar ou remover aplicativos.
Programas instalados|Lista os programas reconhecidos pelo WinGet.
Instalar com WinGet|Busca e instala os programas selecionados após confirmação.
Atualizar com WinGet|Lista atualizações e permite selecionar vários programas.
Buscar pacote|Busca programas no catálogo WinGet pelo nome.
Pasta do aplicativo|Abre o diretório desta cópia portátil.
Ferramentas locais|Abre o diretório dos executáveis opcionais.
Dados e histórico|Abre a pasta de registros, relatórios e cópias de rede.""".splitlines()
)

DICAS.update({
    "Verificar e Reparar Windows": "Diagnostica a imagem e os arquivos protegidos com DISM e SFC. Reparos exigem confirmação.",
    "Saúde dos discos": "Apresenta saúde, contadores do Windows e SMART quando disponíveis.",
    "Remover malware": "Abre a ferramenta de remoção da Microsoft (MRT), se disponível.",
    "Analisar armazenamento": "Localiza arquivos grandes, duplicados e pastas vazias sem excluir dados.",
    "Diagnosticar rede": "Verifica as interfaces, a rota padrão e a configuração de DNS sem alterar ajustes.",
    "Gerar QR Code": "Cria uma imagem offline para copiar ou salvar como PNG.",
})

DICAS["Manutenção personalizada"] = "Escolha verificações para executar em sequência, sem reparos automáticos."
DICAS["Limpeza seletiva"] = "Analisa temporários, caches e relatórios antigos do perfil. Revise os arquivos e confirme antes de excluir."

DICAS.update({
    "Corrigir referências do registro": "Identifica referências inválidas de aplicativos, inicialização e desinstaladores. Revise cada item antes de removê-lo.",
    "Avaliar desempenho do computador": "Executa a avaliação nativa do Windows e compara os resultados com avaliações anteriores.",
    "Reparar barra de tarefas": "Reinicia a interface do Explorer da sessão atual após confirmação.",
    "Atualizar ícones": "Solicita ao Windows a atualização dos ícones exibidos.",
    "Consultar senhas Wi-Fi": "Consulta o perfil Wi-Fi escolhido. Não salva as senhas no histórico.",
    "Detalhes dos aplicativos": "Consulte nome, versão, fabricante e tamanho dos programas registrados.",
    "Desinstalar com WinGet": "Desinstala os pacotes selecionados e permite revisar as sobras detectadas.",
    "Revisar resíduos de aplicativos": "Identifica possíveis resíduos por registros de desinstalação; permite enviá-los à Lixeira.",
    "Vídeos e áudios": "YouTube MP3/MP4: baixe vídeos e músicas apenas com autorização; também converte arquivos locais para MP3.",
    "Navegação privada com Tor": "Abre o Tor Browser localizado no computador pelo desktop; não altera a rede do sistema.",
    "Recuperar arquivos apagados": "Busca registros excluídos e recupera arquivos em outro disco físico.",
})

DICAS.update({
    "Configurações do mouse": "Consulta e ajusta a velocidade do ponteiro mediante confirmação.",
    "Privacidade do Windows e Office": "Controla políticas de diagnóstico e assistentes legados, com reversão.",
    "Aplicativos nativos": "Remove aplicativos opcionais da conta atual, preservando componentes essenciais.",
})

DICAS.update({
    "Analisar proteção": "Audita exclusões do Defender, persistência e indicadores conhecidos; correções são individuais.",
    "Buscar arquivos": "Localiza arquivos por nome usando um índice local atualizado sob demanda.",
    "Identificar arquivos bloqueados": "Identifica processos que utilizam um arquivo e permite solicitar o fechamento normal de aplicativos.",
})


# Descrições compactas, independentes das explicações técnicas dos tooltips.
DESCRICOES = {
    "Hardware":"Componentes do computador", "Informações do sistema":"Especificações do Windows",
    "Versão do Windows":"Edição e compilação", "DirectX • diagnóstico":"DirectX e drivers de vídeo e áudio",
    "Ativação":"Licenciamento do Windows", "Verificar disco":"Verificar erros na unidade do Windows",
    "Memória RAM":"Testar memória após reiniciar", "Saúde dos discos":"Indicadores de saúde",
    "Segurança":"Central de segurança", "Verificação rápida":"Analisar ameaças",
    "Remover malware":"Verificação com Microsoft MRT", "Confiabilidade":"Histórico de estabilidade",
    "Eventos":"Registros do sistema", "Buscar arquivos":"Buscar por nome e filtros",
    "Arquivos temporários":"Gerenciar armazenamento",
    "Modo de Jogo":"Configurações de jogos", "Inicialização":"Aplicativos de inicialização",
    "Verificar integridade":"Arquivos e imagem do Windows", "Reparar Windows":"Reparar imagem e arquivos",
    "Reparar disco":"Corrigir erros da unidade do Windows", "Recuperação do Windows":"Reiniciar em opções avançadas",
    "Limpeza de componentes":"Componentes antigos do Windows",
    "Gerar QR Code":"Criar códigos offline", "Identificar arquivos bloqueados":"Identificar e liberar arquivos em uso",
    "Recuperar arquivos apagados":"Tentar restaurar arquivos já excluídos",
}
def descricao_acao(nome):
    return DESCRICOES.get(nome,"")

def icone_acao(nome,grupo):
    # Identidades visuais explícitas têm prioridade sobre palavras genéricas.
    especificos = {
        "Dispositivos":"cpu", "Recursos":"activity", "Serviços":"settings",
        "Agendador":"calendar", "Windows Update":"refresh", "Recursos opcionais":"package",
        "Painel de Controle":"settings", "Propriedades do sistema":"monitor",
        "Som":"speaker", "Configurações do mouse":"mouse", "Políticas de grupo":"settings",
        "Privacidade do Windows e Office":"shield", "Gerar QR Code":"qr",
        "Conversor de arquivos":"refresh", "Renomear arquivos em lote":"file", "Testar teclado e mouse":"mouse", "Dispositivos da rede local":"network",
        "Vídeos e áudios":"media", "Navegação privada com Tor":"network",
        "Atualizar DirectX":"refresh", "Limpeza completa":"clean",
        "Inicialização":"power", "Avaliar desempenho do computador":"activity",
        "Jogos e gráficos":"game", "Reparar interface":"repair",
        "Ativação":"shield", "Ponto de restauração":"history",
    }
    if nome in especificos:
        return especificos[nome]
    n=nome.casefold()
    for palavras,icone in (
        (("buscar","localizar","bloquead"),"search"),
        (("disco","armazenamento"),"disk"),
        (("hardware","memória"),"cpu"),
        (("segurança","malware","integridade","sfc","dism","verificação"),"shield"),
        (("reparar","corrigir"),"repair"),
        (("rede","dns","wi-fi","ping","rota"),"network"),
        (("arquivo","limpeza","lixeira","resíduo"),"file"),
        (("restaura","recupera","histórico","eventos","confiabilidade"),"history"),
        (("energia","deslig","inicialização","hibernação"),"power"),
        (("programa","aplicativo","winget","instalar"),"package"),
        (("windows","sistema","directx","vídeo"),"monitor"),
    ):
        if any(p in n for p in palavras):return icone
    return str(grupo)

DICAS.update({
"Verificar integridade":"Analisa a imagem do Windows e verifica arquivos protegidos sem reparo.",
"Reparar Windows":"Executa DISM RestoreHealth e depois SFC scannow, após confirmação.",
"Reparar disco":"Executa CHKDSK /f na unidade do sistema; pode exigir reinicialização.",
"Recuperação do Windows":"Reinicia o computador nas opções avançadas após confirmação.",
"Limpeza de componentes":"Analisa o WinSxS e permite limpeza quando recomendada, sem ResetBase.",
})

for _nome in ("Verificar SFC","Verificar DISM","Reparar SFC","Reparar DISM","Verificar e Reparar Windows"):
    DICAS.pop(_nome,None)

DICAS.pop("Gerenciador de tarefas", None)

for _nome in ("Desinstalar programas","Programas instalados","Atualizar com WinGet","Detalhes dos aplicativos","Desinstalar com WinGet"):
    DICAS.pop(_nome,None)
DICAS["Gerenciar aplicativos"]="Consulte programas instalados, atualize via WinGet ou desinstale pelo método disponível, com confirmação."
DESCRICOES["Gerenciar aplicativos"]="Inventário, atualização e desinstalação"

for _nome in ("Arquivos temporários","Pasta temporária","Temporários Windows","Limpeza de disco","Esvaziar lixeira","Cache da Store","Pasta Prefetch","Limpeza seletiva","Limpeza de componentes"):
    DICAS.pop(_nome,None)
DICAS["Limpeza completa"]="Analise temporários, caches e relatórios. Inclui opções de Lixeira e componentes do Windows, com revisão."
DESCRICOES["Limpeza completa"]="Remover temporários, caches e itens da Lixeira"

DICAS["Instalar aplicativos"]=DICAS.pop("Instalar com WinGet")
DICAS.pop("Revisar resíduos de aplicativos",None)
DESCRICOES["Instalar aplicativos"]="Instalar programas via WinGet"

DICAS.pop("Instalador DirectX",None)
DICAS["Atualizar DirectX"]="Baixa e valida o instalador oficial das bibliotecas legadas. A versão moderna do DirectX é mantida pelo Windows Update."
DESCRICOES["Atualizar DirectX"]="Componentes legados oficiais"

DICAS.update({"Energia":"Gerencie planos, tempos da tela e suspensão, hibernação e diagnóstico energético.",
              "Jogos e gráficos":"Acesse ajustes de jogos, barra de jogos e preferência gráfica.",
              "Reparar interface":"Reinicie o Explorer ou atualize os ícones após revisão."})
DESCRICOES.update({"Energia":"Planos, tela e suspensão","Jogos e gráficos":"Modo de jogo e GPU",
                   "Reparar interface":"Explorer e ícones"})

DICAS.update({"Conversor de arquivos":"Converta imagens, áudio e vídeo localmente, sem sobrescrever originais.",
              "Renomear arquivos em lote":"Revise novos nomes e altere arquivos selecionados com opção de desfazer.",
              "Dispositivos da rede local":"Detecte vizinhos IPv4 no segmento de rede escolhido.",
              "Testar teclado e mouse":"Teste teclas, botões, rolagem e frequência observada de eventos."})
DESCRICOES.update({"Conversor de arquivos":"Imagens, áudio e vídeo","Renomear arquivos em lote":"Prévia e desfazer","Dispositivos da rede local":"Identificar IP e MAC","Testar teclado e mouse":"Teclas, botões e movimento"})


# Finalidades curtas; os detalhes técnicos continuam nos tooltips.
DESCRICOES.update({
    "Vídeos e áudios":"Baixar vídeos e músicas do YouTube",
    "Analisar armazenamento":"Arquivos grandes, duplicados e pastas vazias",
    "Recursos":"Uso de CPU, memória, disco e rede",
    "Estatísticas":"Tráfego e erros por adaptador",
    "Propriedades avançadas":"Duplex, Jumbo e buffers de rede",
    "Navegação privada com Tor":"Abrir Tor Browser",
    "Dados e histórico":"Abrir pasta de registros e relatórios",
    "3DP Chip":"Consultar drivers pelo 3DP Chip",
    "Recursos opcionais":"Consultar componentes do Windows",
    "Cancelar desligamento":"Cancelar desligamento agendado",
})
