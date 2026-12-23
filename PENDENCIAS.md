# WinOptimus — revisão do candidato 1.3.10 (22/12/2026)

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
| 06 | Indicador indeterminado, etapas reais e percentual emitido pelo DISM/SFC quando disponível; sem estimativa fictícia. |
| 07 | Separação do resumo DISM/SFC e saída técnica. |
| 08 | Resultados extensos do despachante com detalhes recolhidos e exportação; outras interfaces precisam revisão. |
| 13 | Entrada das operações com confirmação explícita; diálogos que já contêm controles próprios continuam exigindo suas confirmações. Testar cancelamentos no Windows. |
| 20 | Central de operações com fila de pedidos, revisão quando chega a vez, visualização e remoção da fila. Buscas, QR e consultas independentes durante manutenção; alterações administrativas em série por segurança. |
| 21 | Atalho Gerenciador de tarefas removido, monitoramento preservado. |
| 28 | Estilo comum de abas, progresso e diálogos, tabelas integradas. Auditoria visual global e traduções novas ainda pendentes. |

## Integrações

| ID | Situação nesta revisão |
| --- | --- |
| 09 | Otimização de volumes NTFS fixos por Optimize-Volume conforme mídia; análise separada e revalidação da identidade. Não validada em máquina real. |
| 10 | Modo de Jogo permanece no Windows; não usar política/Registro não documentado sem validar. |
| 11 | Consultas integradas a dispositivos, serviços, agendador, recursos opcionais, inicialização, eventos, som, atualizações, rede e segurança. Consultas de informações do sistema, versão do Windows, confiabilidade, processos e disponibilidade de atualizações adicionadas. Gerenciamento avançado ainda usa ferramenta nativa. |
| 12 | Arquivos temporários unificados na Limpeza completa. |
| 14 | Consulta Defender, firewall e ameaças; verificação rápida/completa e assinatura com confirmação. Testar Defender ativo/passivo. |
| 15 | Fluxo único de seleção, prévia e execução em lote. Store analisada por arquivo, Lixeira estimada pela API Shell, DISM apenas se recomendado; confirmação antes das exclusões. Espaço do DISM não estimado. |
| 16 | Categorias Energia, Jogos e gráficos e Reparar interface agrupadas. Planos e tempos de tela/suspensão AC/DC integrados; hibernação e diagnóstico mantidos. Jogos/gráficos avançados permanecem no Windows. |
| 17 | Seletor de idioma compacto; tema claro/escuro persistido (escuro padrão). Verificar contraste e layout no Windows. |
| 18 | Ferramentas administrativas com consultas nativas e configuração de velocidade do mouse pela API; demais controles/comandos externos a integrar quando seguros. |
| 19 | Recuperação própria de arquivos adiada por decisão do proprietário. WinFR original preservado. |
| 22 | Políticas com duas colunas, aplicação conjunta transacional das mudanças explícitas e restauração preservada. |
| 23 | Privacidade com duas colunas e aplicar selecionadas; cada política mantém seu diário individual. Falha intermediária pode deixar alterações anteriores aplicadas, com aviso e possibilidade de restaurar. |
| 24 | Download HTTPS restrito ao domínio Microsoft, limite de tamanho, validação Authenticode Microsoft e execução do instalador oficial. Não suprime a interface/licença da Microsoft; validar URL e instalação no Windows. |
| 25 | QR com seletor fechado de 128/256/512/1024/2048 px, 512 padrão. |
| 26 | Programas: Instalar aplicativos, Gerenciar aplicativos e Aplicativos nativos. Inventário, atualização/desinstalação WinGet com reconsulta, revisão de resíduos. Painel lateral de detalhes, ícones locais com monogramas de fallback e atualização de todos após confirmação. Desinstalador clássico para não reconhecidos preservado. |
| 27 | Filtro Bloatware/Utilitários/Todos, lista de permissão preservada, descrição e seleção coletiva. Painel em duas colunas e monogramas locais; ícones proprietários dos pacotes não são baixados. |
| 29 | Tabela de rotas e rastreamento por saltos/latência com exportação CSV; consultas não alteram a rede. |
| 30 | Consulta de partições, capacidade e estado; mapa gráfico em escala por disco, somente leitura, com distinção de partições do sistema e intervalos não listados. Formatar/excluir/redimensionar implementados com restrição a VHD/VHDX GPT NTFS, revalidação de identidade e confirmação do alvo. Discos físicos bloqueados até testes reais; homologação visual ainda pendente. O gerenciador clássico permanece como acesso avançado mediante confirmação. |

## Referências de implementação e validação

- [Optimize-Volume](https://learn.microsoft.com/powershell/module/storage/optimize-volume): operação padrão conforme a mídia.
- [Get-NetRoute](https://learn.microsoft.com/powershell/module/nettcpip/get-netroute), [Get-NetAdapterStatistics](https://learn.microsoft.com/powershell/module/netadapter/get-netadapterstatistics).
- [Get-ScheduledTask](https://learn.microsoft.com/powershell/module/scheduledtasks/get-scheduledtask), [Get-WindowsOptionalFeature](https://learn.microsoft.com/powershell/module/dism/get-windowsoptionalfeature), [Get-MpComputerStatus](https://learn.microsoft.com/powershell/module/defender/get-mpcomputerstatus).
- [SystemParametersInfo](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-systemparametersinfoa): velocidade do mouse, sessão interativa verificada.
- [DirectX oficial](https://www.microsoft.com/en-us/download/details.aspx?id=35): bibliotecas legadas não mudam a versão do DirectX do Windows.
- Testes locais: sintaxe de todos os módulos, consistência ACTIONS/DICAS, 9 testes de consultas/validação simuladas, 7 testes incrementais e simulação da manutenção unificada.
- Sem compilação remota, PySide6 não disponível neste ambiente. Testes Qt, integração real Windows 10/11 e testes de alterações administrativas pendentes. Os scripts de regressão Windows foram ajustados ao novo catálogo e confirmações, mas não executados.
- Arquivos do atualizador e recuperação original preservados; versão do candidato incrementada para 1.3.10 pois a main está em 1.3.9. Protocolo 1.3.4 validado por simulação com fontes autênticas da tag. A política aprovada posteriormente é manter o protocolo 1 a partir da 1.3.9 e validar até as três últimas estáveis anteriores; versões mais antigas podem usar o instalador completo.
- O código usa o executável empacotado pelo PyInstaller; uma compilação de distribuição será necessária quando a versão final for produzida, mas nenhuma foi feita nesta etapa.
- O script de compilação local passa a verificar LICENSE, ícone, fontes e requisitos obrigatórios antes de instalar dependências/empacotar, evitando repetir o erro do ZIP anterior.

- Nesta revisão, executados com sucesso: 9 testes de consultas/segurança, 7 de atualização incremental, 6 de NTFS (1 nativo não executado), manutenção unificada, teste de protocolo original 1.3.4 e sintaxe Python. Os testes de interface Qt e as operações no Windows ainda precisam ser executados. Nenhum comando administrativo real foi executado.
- As operações avançadas de serviços, dispositivos, configuração gráfica e atualização do Windows não substituem integralmente os painéis do sistema; mantêm acesso nativo quando não há implementação segura. Não desabilitar o orquestrador do Windows Update ou aplicar registros não documentados.
- O candidato não está publicado e não deve ser tratado como atualização disponível antes da geração e validação dos binários.

## Revisão visual pós-1.3.10
- Correções incrementais nos fluxos de confirmação, catálogo, gerenciador e aplicativos nativos, inicialização, discos, informações de sistema, Windows Update, políticas/privacidade, mouse, DirectX e configurações. QR Code e paletas aprovadas preservados.
- Inicialização: gerenciamento reversível restrito ao Run da conta interativa; outras origens usam o Windows. Mouse: API oficial, esquemas de ponteiro no painel nativo; sem alteração automática. DirectX: instalador oficial mantém os próprios termos. Discos físicos continuam protegidos.
- A validação visual é feita com capturas dos widgets reais do Qt usando dados de teste; nenhuma alteração real do sistema durante a captura. Publicação condicionada à inspeção e à validação funcional.
- Validação em Windows: duas execuções de captura Qt e regressão aprovadas; 16 telas revisadas na segunda execução, incluindo tema claro. Fundos de rolagem e largura dos cartões corrigidos após a primeira inspeção. Dados de teste simulados; não equivalem a testar alterações reais em um computador pessoal.
- Candidato 1.3.11: execução de publicação condicionada à auditoria de dependências e testes de migração direta do atualizador. Configurações administrativas reais (mouse, inicialização, políticas, partições virtuais) e instalação DirectX ainda exigem testes manuais específicos; opções avançadas permanecem no Windows.

## Revisão pós-1.3.11
- Som, adaptadores e informações de rede: painéis visuais próprios, consulta automática, atualização manual e detalhes por registro, exportação de rede somente sob solicitação. Configurações avançadas ainda abrem o Windows.
- Gerenciador de aplicativos: checkboxes explícitos em atualização/desinstalação, contador, revisão única, deduplicação dos IDs de fila. Aplicativos nativos: filtros mutuamente exclusivos preservando allowlist e seleção.
- WinSAT: notas e barras proporcionais à escala, tempo decorrido, progresso indeterminado e histórico acessível em menu. Manutenção personalizada: quatro cartões com seleção, revisão e execução anterior preservadas.
- DirectX: redistribuível oficial completo, extração e instalação silenciosa, validação Authenticode de executáveis, verificação posterior de DLLs x86/x64 e estado final conforme código e presença de componentes. Não atualiza a versão DirectX do Windows. Referência: https://learn.microsoft.com/windows/win32/dxtecharts/top-issues-for-windows-titles e https://www.microsoft.com/pt-br/download/details.aspx?id=8109.
- A validação real do instalador Microsoft ocorre somente em VM descartável; não executa manutenção no computador do usuário.
- Validação pós-1.3.11: capturas Qt (22 telas) revisadas, filtros disjuntos e seleção múltipla testados, regressões aprovadas. Consultas reais e instalação silenciosa do DirectX concluídas na VM Windows, com DLLs representativas verificadas. Correções intermediárias de carregamento do módulo de assinatura e de agrupamento de interfaces aprovadas na última execução. Nenhuma alteração administrativa no computador do usuário.
