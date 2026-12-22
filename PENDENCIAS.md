# WinOptimus — revisão do candidato 1.3.9 (22/12/2026)

Estado: trabalho em desenvolvimento, **não publicar** até a validação no Windows.
As 30 pendências dos testes manuais são mantidas individualmente; "implementado" abaixo
significa código escrito, não homologação visual ou execução real no Windows.

## Segurança, execução e interface

| ID | Situação nesta revisão |
| --- | --- |
| 01 | Nome GPU com quebra de linha e tooltip; conferir tamanho visual no Windows. |
| 02 | Busca do NVIDIA-SMI também na pasta oficial NVSMI; CPU/GPU sem sensor confiável são N/D. Medição de CPU/AMD continua pendente. |
| 03 | Atalhos administrativos com ícones distintos; conferir visual. |
| 04 | Unidade Mbps incluída na taxa de download. |
| 05 | Progresso compacto, etapa e tempo no rodapé, botão Ocultar. Conferir visual. |
| 06 | Indicador indeterminado e etapas reais; percentual interno DISM/SFC não implementado. |
| 07 | Separação do resumo DISM/SFC e saída técnica. |
| 08 | Resultados extensos do despachante com detalhes recolhidos e exportação; outras interfaces precisam revisão. |
| 13 | Entrada das operações com confirmação explícita; diálogos que já contêm controles próprios continuam exigindo suas confirmações. Testar cancelamentos no Windows. |
| 20 | Concorrência parcial segura: buscas, QR e consultas independentes durante manutenção; alterações conflitantes bloqueadas. Fila geral e central para múltiplas tarefas administrativas ainda pendentes. |
| 21 | Atalho Gerenciador de tarefas removido, monitoramento preservado. |
| 28 | Estilo comum de abas, progresso e diálogos, tabelas integradas. Auditoria visual global e traduções novas ainda pendentes. |

## Integrações

| ID | Situação nesta revisão |
| --- | --- |
| 09 | Otimização de volumes NTFS fixos por Optimize-Volume conforme mídia; análise separada e revalidação da identidade. Não validada em máquina real. |
| 10 | Modo de Jogo permanece no Windows; não usar política/Registro não documentado sem validar. |
| 11 | Consultas integradas a dispositivos, serviços, agendador, recursos opcionais, inicialização, eventos, som, atualizações, rede e segurança. Gerenciamento avançado ainda usa ferramenta nativa. |
| 12 | Arquivos temporários unificados na Limpeza completa. |
| 14 | Consulta Defender, firewall e ameaças; verificação rápida/completa e assinatura com confirmação. Testar Defender ativo/passivo. |
| 15 | Limpeza completa engloba temporários, caches, relatórios, Prefetch excepcional e ações complementares Store/DISM/Lixeira. A estimativa individual vale para os arquivos analisados; Store/DISM/Lixeira ainda têm fluxo separado dentro da ferramenta. |
| 16 | Otimizar discos e Inicialização integrados (esta última apenas consulta); agrupamentos de energia, jogos/gráficos e reparo de interface pendentes. |
| 17 | Seletor de idioma compacto; opções de tema e demais preferências pendentes. |
| 18 | Ferramentas administrativas com consultas nativas e configuração de velocidade do mouse pela API; demais controles/comandos externos a integrar quando seguros. |
| 19 | Recuperação própria de arquivos adiada por decisão do proprietário. WinFR original preservado. |
| 22 | Políticas com duas colunas, aplicação conjunta transacional das mudanças explícitas e restauração preservada. |
| 23 | Privacidade com duas colunas e aplicar selecionadas; cada política mantém seu diário individual. Falha intermediária pode deixar alterações anteriores aplicadas, com aviso e possibilidade de restaurar. |
| 24 | Renomeado Atualizar DirectX, explicação de bibliotecas legadas; download, assinatura e instalação silenciosa ainda não integrados. |
| 25 | QR com seletor fechado de 128/256/512/1024/2048 px, 512 padrão. |
| 26 | Programas: Instalar aplicativos, Gerenciar aplicativos e Aplicativos nativos. Inventário, atualização/desinstalação WinGet com reconsulta, revisão de resíduos. Painel detalhado com ícones e seleção/atualização de todos ainda pendentes. Desinstalador clássico para não reconhecidos preservado. |
| 27 | Filtro Bloatware/Utilitários/Todos, lista de permissão preservada, descrição e seleção coletiva. A prévia em duas colunas e ícones oficiais ainda precisa implementação visual. |
| 29 | Tabela de rotas e rastreamento por saltos/latência com exportação CSV; consultas não alteram a rede. |
| 30 | Consulta de partições, capacidade e estado; mapa gráfico em escala por disco, somente leitura, com distinção de partições do sistema e intervalos não listados. Validação visual no Windows e alterações de partição ainda pendentes. Formatar/excluir/redimensionar só serão habilitados após proteção de identidade/alvo e testes em disco virtual. O gerenciador clássico permanece como acesso avançado mediante confirmação. |

## Referências de implementação e validação

- [Optimize-Volume](https://learn.microsoft.com/powershell/module/storage/optimize-volume): operação padrão conforme a mídia.
- [Get-NetRoute](https://learn.microsoft.com/powershell/module/nettcpip/get-netroute), [Get-NetAdapterStatistics](https://learn.microsoft.com/powershell/module/netadapter/get-netadapterstatistics).
- [Get-ScheduledTask](https://learn.microsoft.com/powershell/module/scheduledtasks/get-scheduledtask), [Get-WindowsOptionalFeature](https://learn.microsoft.com/powershell/module/dism/get-windowsoptionalfeature), [Get-MpComputerStatus](https://learn.microsoft.com/powershell/module/defender/get-mpcomputerstatus).
- [SystemParametersInfo](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-systemparametersinfoa): velocidade do mouse, sessão interativa verificada.
- [DirectX oficial](https://www.microsoft.com/en-us/download/details.aspx?id=35): bibliotecas legadas não mudam a versão do DirectX do Windows.
- Testes locais: sintaxe de todos os módulos, consistência ACTIONS/DICAS, 6 testes de consultas simuladas, 7 testes incrementais e simulação da manutenção unificada.
- Sem compilação remota, PySide6 não disponível neste ambiente. Testes Qt, integração real Windows 10/11 e testes de alterações administrativas pendentes. Os scripts de regressão Windows foram ajustados ao novo catálogo e confirmações, mas não executados.
- Arquivos do atualizador, versão e recuperação original comparados byte a byte com a revisão anterior. A compatibilidade real 1.3.4 do novo candidato ainda exige validação definitiva antes da release.
- O código usa o executável empacotado pelo PyInstaller; uma compilação de distribuição será necessária quando a versão final for produzida, mas nenhuma foi feita nesta etapa.
- O script de compilação local passa a verificar LICENSE, ícone, fontes e requisitos obrigatórios antes de instalar dependências/empacotar, evitando repetir o erro do ZIP anterior.
