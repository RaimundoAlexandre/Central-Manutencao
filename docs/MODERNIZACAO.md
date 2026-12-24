# Modernização do WinOptimus — etapa 01: inventário e organização

Base estável: **1.3.13**, commit `7ce2c42d6ccd868750fc9e32e295e0857bc3d3e7`.
Escopo: inventário e contrato de implementação; não altera interface, executável, ações administrativas nem versão publicada.
Referências aprovadas pelo criador: **Painel WinOptimus em Neon Azul.png** (organização) e **Painel WinOptimus em Tema Escuro.png** (padrão visual dos painéis). Os números, estados e marcas das imagens são ilustrativos, não dados de usuários.

## Organização de destino

A ordem da navegação segue o painel geral aprovado: Início, Manutenção, Otimização, Diagnóstico, Programas, Sistema, Rede, Armazenamento, Ferramentas, Histórico, Reversão, Configurações e Sobre.
Cada função tem um destino principal. Os atalhos do Início e da busca apontam para o mesmo fluxo, não duplicam implementações. As ações internas mantêm acesso no painel-pai. Não confundir “Manutenção” (limpeza) com “Manutenção personalizada” (fila de verificações).

- **Início:** indicadores reais de CPU/GPU/RAM/unidades/rede, análise rápida iniciada pelo usuário, atalhos e categorias. Hardware detalhado com uma entrada principal em Sistema; ponto de restauração e busca também acessíveis globalmente.
- **Manutenção:** limpeza completa e registro; apresentar prévia/seleção e execução única, sem apagar automaticamente por abrir um cartão.
- **Otimização:** ajustes do Windows, inicialização, energia, desempenho, jogos e gráficos, fila de verificações.
- **Diagnóstico:** integridade, reparo, recuperação, segurança e eventos; consultas separadas de alterações.
- **Programas:** instalar, gerenciar, atualizar, desinstalar, aplicativos nativos e resíduos; evitar duplicação de botões. Bloatware é uma classificação revisável de aplicativos dispensáveis, não sinônimo de todos os apps nativos ou utilitários.
- **Sistema:** informações do PC, dispositivos, serviços, Windows Update, propriedades, políticas, privacidade, som e mouse.
- **Rede:** análise e informações, conexões, rotas e ajustes.
- **Armazenamento:** espaço, unidades, saúde, otimização, partições; autenticidade será uma função posterior.
- **Ferramentas:** utilitários, mídia, QR, arquivos bloqueados, compatibilidade e desligamento.
- **Histórico / Reversão:** histórico existente continua íntegro; futura reversão só para alterações efetivamente registradas e reversíveis. Nunca prometer desfazer limpeza irreversível.
- **Configurações / Sobre:** tema, idioma, dados, versão, autor, atualização integrada, download oficial.

## Inventário verificável

67 entradas presentes em GROUPS e 10 entradas internas adicionais de ACTIONS. A coluna “Chave atual” é o identificador existente, não uma proposta de renomear IDs. A classificação descreve a organização futura; o mecanismo é o existente (incluindo atalhos externos). Não representa validação funcional em Windows.

| Chave atual | Origem 1.3.13 | Destino | Implementação/controle existente |
|---|---|---|---|
| Limpeza completa | Limpeza | Manutenção / Limpeza e registro | limpeza.py — seleção de categorias e extras; análise e remoção agrupadas |
| Corrigir referências do registro | Limpeza | Manutenção / Limpeza e registro | registro.py — análise conservadora e revisão |
| Inicialização | Otimização | Otimização / Desempenho e inicialização | inicializacao.py — inventário, estado e alteração explícita |
| Manutenção personalizada | Otimização | Otimização / Desempenho e inicialização | selecao_manutencao.py — fila de verificações; preservar seleção |
| Avaliar desempenho do computador | Otimização | Otimização / Desempenho e inicialização | desempenho.py — WinSAT, iniciar sob demanda |
| Energia | Otimização | Otimização / Energia | operacoes.py + energia.py — painel, planos e suspensão |
| Planos de energia | Interna | Otimização / Energia | powercfg /list; seletor de planos |
| Tela e suspensão | Interna | Otimização / Energia | ms-settings:powersleep; painel de energia |
| Diagnóstico energético | Interna | Otimização / Energia | powercfg /energy; relatório |
| Hibernação | Interna | Otimização / Energia | powercfg /h; confirmar alteração |
| Jogos e gráficos | Otimização | Otimização / Jogos e gráficos | operacoes.py — grupo de opções |
| Modo de Jogo | Interna | Otimização / Jogos e gráficos | ms-settings:gaming-gamemode |
| Xbox Game Bar | Interna | Otimização / Jogos e gráficos | ms-settings:gaming-gamebar |
| Gráficos e HAGS | Interna | Otimização / Jogos e gráficos | ms-settings:display-advancedgraphics |
| Verificar integridade | Diagnóstico | Diagnóstico / Integridade e reparo | sistema.py — DISM ScanHealth e SFC verifyonly |
| Reparar Windows | Diagnóstico | Diagnóstico / Integridade e reparo | sistema.py — DISM RestoreHealth e SFC scannow; confirmação |
| Reparar interface | Otimização | Diagnóstico / Integridade e reparo | operacoes.py — grupo sem execução automática |
| Reparar barra de tarefas | Interna | Diagnóstico / Integridade e reparo | manutencao.py — reinício do Explorer com confirmação |
| Atualizar ícones | Interna | Diagnóstico / Integridade e reparo | manutencao.py — reconstrução de cache |
| Memória RAM | Diagnóstico | Diagnóstico / Integridade e reparo | mdsched.exe — revisão antes da reinicialização |
| Confiabilidade | Diagnóstico | Diagnóstico / Integridade e reparo | consultas_windows.py — CIM; acesso avançado |
| Eventos | Diagnóstico | Diagnóstico / Integridade e reparo | consultas_windows.py — Get-WinEvent; acesso avançado |
| Recuperação do Windows | Diagnóstico | Diagnóstico / Integridade e reparo | shutdown /r /o; confirmar e alertar para salvar o trabalho |
| Segurança | Diagnóstico | Diagnóstico / Segurança e recuperação | consultas_windows.py + integradas.py — Defender, firewall e ameaças |
| Verificação rápida | Diagnóstico | Diagnóstico / Segurança e recuperação | Start-MpScan QuickScan; início explícito |
| Remover malware | Diagnóstico | Diagnóstico / Segurança e recuperação | mrt.exe — interface oficial; indisponibilidade tratada |
| Ponto de restauração | Diagnóstico | Diagnóstico / Segurança e recuperação | Checkpoint-Computer; autorização, sem criação automática ao navegar |
| Gerenciar aplicativos | Programas | Programas / Catálogo e gestão | gerenciar_apps.py + residuos.py + WinGet — lista, atualização, remoção e resíduos |
| Instalar aplicativos | Programas | Programas / Catálogo e gestão | selecao.py + WinGet — catálogo, pesquisa, revisão e fila |
| Buscar pacote | Interna | Programas / Catálogo e gestão | selecao.py + WinGet — pesquisa interna do catálogo |
| Aplicativos nativos | Programas | Programas / Catálogo e gestão | apps_nativos.py — inventário, categorias e remoção conservadora |
| Hardware | Diagnóstico | Sistema / Sobre o computador | hardware.py, detalhes.py e sistema.py — inventário, detalhes; psutil/CIM |
| Informações do sistema | Diagnóstico | Sistema / Sobre o computador | consultas_windows.py — CIM; alternativa msinfo32 |
| Versão do Windows | Diagnóstico | Sistema / Sobre o computador | consultas_windows.py — CIM |
| Ativação | Diagnóstico | Sistema / Sobre o computador | slmgr.vbs /xpr |
| DirectX • diagnóstico | Diagnóstico | Sistema / Sobre o computador | dxdiag.exe — relatório oficial |
| Recursos | Ferramentas | Sistema / Sobre o computador | consultas_windows.py — Get-Process; monitor oficial avançado |
| Windows Update | Ferramentas | Sistema / Administração | integradas.py + consultas_windows.py — histórico e busca WUA; instalação oficial |
| Dispositivos | Ferramentas | Sistema / Administração | consultas_windows.py — Get-PnpDevice; acesso avançado |
| Serviços | Ferramentas | Sistema / Administração | consultas_windows.py — Get-CimInstance; acesso avançado |
| Agendador | Ferramentas | Sistema / Administração | consultas_windows.py — Get-ScheduledTask; acesso avançado |
| Recursos opcionais | Ferramentas | Sistema / Administração | consultas_windows.py — Get-WindowsOptionalFeature; acesso avançado |
| Painel de Controle | Ferramentas | Sistema / Administração | control.exe — atalho oficial |
| Propriedades do sistema | Ferramentas | Sistema / Administração | sysdm.cpl — atalho oficial |
| Som | Ferramentas | Sistema / Administração | paineis_consulta.py — dispositivos e módulos de consulta |
| Configurações do mouse | Ferramentas | Sistema / Administração | mouse.py — ajustes com revisão |
| Políticas de grupo | Ferramentas | Sistema / Administração | politicas.py — alterações locais e restauração |
| Privacidade do Windows e Office | Ferramentas | Sistema / Administração | privacidade_windows.py — perfis/reversão |
| Informações de rede | Rede | Rede / Informações e ajustes | paineis_consulta.py — IP/DNS/MAC por interface |
| Adaptadores de rede | Rede | Rede / Informações e ajustes | paineis_consulta.py — cartões de adaptadores; opções avançadas |
| Estatísticas | Rede | Rede / Informações e ajustes | consultas_windows.py — Get-NetAdapterStatistics |
| Conexões ativas | Rede | Rede / Informações e ajustes | consultas_windows.py — Get-NetTCPConnection |
| Consultar senhas Wi-Fi | Rede | Rede / Informações e ajustes | manutencao.py — netsh; revelar sob solicitação, não registrar segredo |
| Propriedades avançadas | Rede | Rede / Informações e ajustes | sistema.py — advanced/change_net; revisão |
| Diagnosticar rede | Rede | Rede / Diagnóstico | sistema.py — diagnóstico em segundo plano |
| Ping | Rede | Rede / Diagnóstico | ping.exe — alvo validado |
| Rotas de rede | Rede | Rede / Diagnóstico | integradas.py — Get-NetRoute e tracert |
| Limpar cache DNS | Rede | Rede / Diagnóstico | ipconfig /flushdns; confirmação de execução |
| Analisar armazenamento | Limpeza | Armazenamento / Espaço e saúde | armazenamento.py + utilitarios.py — unidades/pastas, grandes, duplicados, cancelamento |
| Saúde dos discos | Diagnóstico | Armazenamento / Espaço e saúde | smart.py — SMART nativo e smartctl opcional |
| Verificar disco | Diagnóstico | Armazenamento / Espaço e saúde | chkdsk /scan (unidade do sistema no fluxo atual) |
| Reparar disco | Diagnóstico | Armazenamento / Espaço e saúde | chkdsk /f — confirmação e console para agendamento |
| Gerar QR Code | Ferramentas | Ferramentas / Utilitários | utilitarios.py + qrcode — offline |
| Buscar arquivos | Ferramentas | Ferramentas / Utilitários | buscar_arquivos.py + indice_arquivos.py + ntfs_indice.py — busca indexada |
| Identificar arquivos bloqueados | Ferramentas | Ferramentas / Utilitários | arquivos_bloqueados.py — consulta de processos e caminhos |
| Vídeos e áudios | Ferramentas | Ferramentas / Utilitários | midia.py — ferramentas locais opcionais |
| Navegação privada com Tor | Ferramentas | Ferramentas / Utilitários | privacidade.py — abrir/obter Tor oficial opcional |
| Recuperar arquivos apagados | Ferramentas | Ferramentas / Utilitários | recuperacao.py — WinFR; motor próprio fora desta modernização |
| 3DP Chip | Ferramentas | Ferramentas / Compatibilidade e desligamento | ferramentas.py — ferramenta opcional oficial |
| Atualizar DirectX | Ferramentas | Ferramentas / Compatibilidade e desligamento | tela_directx.py + directx.py — componentes legados oficiais verificados |
| Agendar desligamento | Ferramentas | Ferramentas / Compatibilidade e desligamento | shutdown /s /t — tempo validado e confirmação |
| Cancelar desligamento | Ferramentas | Ferramentas / Compatibilidade e desligamento | shutdown /a |
| Pasta do aplicativo | Configurações | Configurações / Dados e instalação | sistema.py — abrir ROOT |
| Ferramentas locais | Configurações | Configurações / Dados e instalação | sistema.py — abrir Ferramentas |
| Dados e histórico | Configurações | Configurações / Dados e instalação | sistema.py — abrir DATA |
 
### Fluxos internos que não são novos cartões

- Limpeza completa: Temporários, Cache de miniaturas, Cache de ícones, Relatórios de falhas, Cache de shaders, Relatórios temporários, Temporários do Windows e Prefetch excepcional; complementos Cache da Store, resíduos de atualização DISM e Lixeira de todas as unidades. Não tornar agressivas as regras/idade atuais; manter erros e ignorados no resultado.
- Armazenamento: selecionar unidade/pasta, limite de arquivos grandes, análise opcional de duplicados, cancelamento; relatório de arquivos/pastas e ações revisadas. Busca indexada independente da análise.
- Programas: abas atuais Informações, Atualizações e Desinstalação; fluxo de resíduos e catálogo WinGet. O inventário do Registro deve permanecer utilizável mesmo quando WinGet falhar. Integrar a visão de apps nativos e resíduos sem duplicar o back-end.
- Segurança: estado do Defender, firewall, ameaças; ponto de restauração; verificação e reparo distintos. Manutenção personalizada usa as quatro verificações atuais (rede, saúde de discos, integridade e disco), não uma fila de reparos automáticos.
- Rede: tabela de rotas e rastreamento, validação de alvo, opções avançadas; senhas sob solicitação.
- Configurações/Sobre: escolha e salvamento de idioma, tema, verificação de atualização, instalador oficial e identificação do autor.
- Dependências opcionais identificadas: 3DP Chip, DirectX, yt-dlp, FFmpeg/FFprobe, Deno, Smartmontools, Tor e WinFR. Opcionais ausentes não podem quebrar o início nem exigir downloads silenciosos.

## Pontos de atenção identificados

- A grade atual usa números de páginas, lista de ícones e SECOES independentes; mudar apenas PAGES quebra roteamento. Migrar como uma unidade e verificar as 77 chaves.
- A maior parte das consultas integradas ainda compartilha TelaIntegrada e tabelas; substituir apresentação de cada função sem trocar sua implementação, incluindo fallbacks.
- A telemetria de armazenamento do painel atual usa DRIVE (unidade do sistema); ampliar para múltiplas unidades sem confundir disco físico, volume e partição.
- Há confirmações genéricas ainda associadas a alguns comandos de leitura; revisar caso a caso, mantendo início explícito em operações longas e as proteções de escrita.
- Políticas e privacidade já têm registros de valores anteriores; a futura Reversão deve compor esses registros existentes e o fluxo de inicialização, não criar um diário concorrente incompatível.
- LEIA-ME.txt contém referência histórica de versão/tag desatualizada; alinhar as instruções públicas quando preparar o lançamento, sem disparar uma publicação agora.

## Contrato da arquitetura e preservação

| Área | Código existente / cuidado |
|---|---|
| Entrada e janela | central.py e janela.py; PySide6-Essentials, QApplication, sinais, QTimer e workers; manter elevação, mutex e encerramento seguro. Não introduzir PyQt paralelo, dependência duplicada ou reescrever back-end. |
| Componentes e tema | tema.py, componentes.py, visual.py, icones/; centralizar tokens de cor, tipografia/espaçamento, estados, cartão, seletor, confirmação, resultado e progresso. Estilo original do WinOptimus, não cópia de outro produto. |
| Navegação | navegacao.py, sistema.py (PAGES/GROUPS/ACTIONS), dicas.py; índices fixos de página, SECOES e ícones devem migrar juntos para IDs estáveis. Criar catálogo único, independente das legendas; tradução não deve mudar IDs. |
| Busca e favoritos | navegacao.py, selecao.py, Dados/favoritos.json; preservar Ctrl+K, dicas/chaves e favoritos existentes. Hoje a busca percorre GROUPS e não os 10 IDs internos; aceitar favoritos internos existentes ou direcionar ao painel-pai sem excluir dados. |
| Execução e segurança | operacoes.py, sistema.py, janela.py, visual.py; painéis não executam alterações ao abrir; fila guarda intenção e não autorização. Confirmar no ponto de execução, uma vez; identificar alvo e revalidar ações destrutivas. Não bloquear consultas independentes; serializar tarefas conflitantes. |
| Dados e idioma | estrutura.py, idioma.py, tema.py, historico.py e Dados/; manter formato/paths, histórico, preferências, tradução e compatibilidade de leitura. Nunca persistir senhas Wi-Fi em histórico. |
| Atualizador | versao.py, Launcher.cs, atualizador.py, incremental.py, aplicar_incremental.py, tela_atualizacao.py, WinOptimus.iss; preservar manifesto/protocolo 1, App/A-B, hashes, origem HTTPS oficial, mutex, confirmação de inicialização, rollback, atalhos, Dados e Ferramentas fora da geração. |
| Empacotamento | requirements.txt, Gerar-instalador.*, Instalar.bat, organizar_build.py, licencas_build.py e GitHub Actions; dependências atuais PySide6-Essentials, psutil, qrcode, send2trash, PyInstaller (build). Ferramentas externas opcionais e redistribuição conforme licença; binário Windows sem Python instalado. |

## Regras da interface aprovada

- Proporção de referência 16:9, interface compacta, barra lateral agrupada, cartões com ícones coerentes por ação, títulos curtos, espaçamento e contraste consistentes. Usar escala e fontes reais; adaptar em vez de cortar texto ou exigir janela maximizada.
- Aplicar tema escuro aprovado com acentos azul/ciano, preservar tema claro e idioma; cores de risco/estado com rótulos, nunca cor isolada. Sem botões repetidos, pop-ups para mera consulta ou tabelas genéricas para telas aprovadas.
- Análise rápida: iniciar exclusivamente por botão; somente leitura; não incluir DISM/SFC de reparo, remoção ou otimização. Resultados reais por item, horário da última análise e cache claramente identificado. Não apresentar pontuação/estado “excelente” sem metodologia validada; ausente/indisponível não equivale a saudável.
- Progresso: etapas e percentuais reais, indeterminado quando não houver medição; cancelamento somente onde seguro. Sem sucesso presumido por apenas abrir instalador/comando. DirectX aguarda resultado verificável; atualizações do Windows conservam o orquestrador oficial.
- Melhoria de otimizações: alterações pendentes por interruptor, risco explicado, marcar recomendadas e Aplicar; recomendações não ativam nada por si mesmas. Reversão guarda valor anterior e identidade do alvo. Inicialização usa ícones e estado real; impacto de boot somente se informação confiável.
- Gestão de apps: seleção múltipla coerente, instalar/atualizar/desinstalar por WinGet quando suportado, resíduos com revisão. Exibir tamanho/data se disponíveis; sem substituir o catálogo aprovado.
- Armazenamento: mostrar todas as unidades, seleção inicial não enganosa; distinguir meio físico e volume, usar otimização adequada, nunca forçar desfragmentação de SSD. Operações de partição hoje protegidas em VHD/VHDX; não remover bloqueio para melhorar visual. Futura autenticidade é tarefa isolada, sem teste de escrita em disco do sistema ou dados reais sem desenho/teste específico.
- Remover abertura de janelas do Windows apenas quando existir API segura e integração validada; manter fallback explícito onde necessário. Recuperação própria de arquivos apagados segue adiada.

## Etapas e condições para avançar

1. Inventário e organização: mapa completo, referências e preservação registrados; sem build/release.
2. Fundação visual: tema/componentes/ícones compartilhados; sem mudanças nas operações.
3. Navegação e painel inicial: catálogo estável, grupos, busca/favoritos, análise manual.
4. Otimização: ajustes e inicialização, fila e confirmação.
5. Programas: catálogo, gestão, nativos, resíduos.
6. Diagnóstico, Sistema, Rede e Manutenção: aplicar componentes específicos e preservar fluxos seguros.
7. Armazenamento, Ferramentas e Reversão: conferir múltiplas unidades, guardas e limites; novos motores somente após testes isolados.
8. Auditoria de código e regressão: testes pontuais agrupados, capturas de widgets reais, Windows 11, escala/temas, permissões, tarefas e cancelamento; nenhuma operação destrutiva em discos reais.
9. Atualização final: um candidato, validação de salto direto das até três últimas versões estáveis elegíveis (a partir de 1.3.13), publicação única pelo atualizador e instalador oficial de fallback. Não gerar releases intermediários para documentação/layout.

A política nova de suporte começa em 1.3.13. Todas as futuras versões devem manter seu protocolo de atualização, sem exigir instalação intermediária. Versões anteriores podem continuar funcionando, mas não fazem parte da garantia/teste; orientar download do instalador oficial e backup de Dados/Ferramentas caso falhem. A janela de testes de até três versões não autoriza quebrar compatibilidade com as demais elegíveis. O protocolo não tem assinatura Authenticode independente, conforme escolha do criador; manter as validações existentes.

## Verificação desta etapa

Comparação estática das chaves do mapa com ACTIONS e GROUPS da base: 77 de 77, sem duplicações nem omissões. A política de seleção das versões elegíveis foi atualizada nos testes, e a suíte local testar_incremental.py passou (8 testes, incluindo a nova base e o limite de três versões). As consultas/ações do Windows não foram executadas. A análise não certifica comportamento no Windows, nem valida a aparência de código que ainda será implementado.


## Etapa 02 — Fundação visual implementada

- Tema centralizado em `tema.py`: papéis de cor, paletas escura e clara, espaçamento, bordas, foco, seleção, desabilitado, estados semânticos e QSS. O tema conserva o arquivo de preferência existente. Acentos azuis/ciano e fundos azul-marinho seguem a referência, sem reconstruir a janela.
- `componentes.py`: cartão, ícone monocromático adaptável, cabeçalho, barra de progresso, gráficos, grade de duas colunas e descrição com reticências em vez de texto cortado. Ícones locais específicos de ferramentas; sem fontes ou bibliotecas adicionais.
- `visual.py` e consumidores: confirmação única com cancelamento padrão, estados legíveis, progresso real e indeterminado. Não alterados os comandos administrativos, os identificadores das ações, o protocolo do atualizador ou o número de versão.
- Verificado com PySide6 6.12.1 e widgets reais Qt (Linux offscreen): tema claro e escuro, contraste, dois estados de seleção mais indeterminado, progresso, ícones, confirmação/cancelamento; `testar_fundacao_visual.py`, `testar_modularizacao.py`, `testar.py` (77 ações, três tamanhos, fonte ampliada e fluxos simulados), `testar_incremental.py` (8 testes). Capturas reais de componentes, confirmação, Início e Ferramentas inspecionadas. Corrigidos a coluna perdida após troca de tema, o limite de altura com fontes maiores e descrições cortadas.
- O teste da fundação foi incluído na validação visual existente. Capturas e regressão no Windows 11 nativo serão repetidas no candidato final; nesta fase não houve compilação, publicação nem execução de manutenção administrativa.
- O desenho definitivo do Início, a nova organização de categorias e as telas específicas ficam nas próximas etapas. Preservar `Central-Manutencao` como nome do repositório: versões instaladas já referenciam este endereço no atualizador.


## Etapa 03 — Navegação e painel inicial implementados

- `catalogo_acoes.py` é a fonte das 13 páginas por IDs estáveis, seções e categorias, incluindo os 67 cartões principais e 10 ações internas. O mapa valida as 77 chaves contra ACTIONS; os comandos originais, favoritos e histórico continuam compatíveis. A busca encontra ações internas nos seus painéis-pai. A navegação, os filtros de histórico e os ícones usam a mesma classificação.
- `dashboard.py` implementa o painel aprovado: boas-vindas compactas, 5 métricas, 8 ações rápidas, 8 categorias, resumo da última manutenção e acesso à atualização. O monitor consulta GPU e volumes fixos em segundo plano, diferencia C:/D: etc. nos detalhes e não inventa leitura indisponível. A interface se adapta a telas menores; tema e idioma na lateral usam a mesma preferência existente.
- `analise_rapida.py`: análise somente ao clicar, 7 consultas isoladas e somente leitura (arquivos elegíveis, inicialização registrada, Defender, dispositivos, saúde informada dos discos, espaço dos volumes e atualizações identificadas via WinGet com limite de 20 s). Sem DISM/SFC, remoção, otimização, instalação, teste de escrita, pontuação de saúde inventada ou conclusão de que todos os drivers/programas estão atualizados. O indicador informa a cobertura das consultas. Falhas aparecem como indisponíveis; cache agregado versionado com data, gravado atomicamente em Dados e validado ao carregar. Nenhum nome de arquivo, serial ou senha é persistido pelo painel.
- A página Reversão direciona aos painéis reversíveis existentes; diário unificado e motor de reversão ficam na etapa 07. O exemplo funcional recebido nesta etapa não modifica o padrão visual nem autoriza expandir o escopo: autenticidade de armazenamento e reversão continuam planejadas; pontuação de saúde, backup pré-formatação e estimativa de valor do PC requerem critérios próprios antes de implementação.
- Verificação local Qt real (PySide6 6.12.1, Linux offscreen): `testar_painel.py` valida as 77 chaves, 13 páginas, atalhos, favoritos antigos, análise manual única, cache válido/corrompido, falhas parciais, dois volumes, seleção de tema e seis combinações de tema/tamanho. Capturas do Início e Sistema nos dois temas, sem rolagem a 1280×720 no painel e menu. `testar.py` valida navegação, 77 ações sem executar comandos, responsividade com fonte maior, seleção, confirmações e regressões simuladas. A validação visual existente inclui o novo teste. A validação funcional nativa do Windows acontecerá no candidato final.
- Esta etapa permanece na branch de modernização. Nenhuma versão, instalador ou publicação nova; manter o salto direto do atualizador desde a 1.3.13.

## Etapa 04 — Otimização e inicialização

- `painel_otimizacoes.py`: aba de ajustes com interruptores, pesquisa, recomendação explícita, estado consultado/pendente, descarte e aplicação agrupada após uma revisão. Desfazer volta ao valor original, inclusive ausência; a seleção não grava ao abrir, pesquisar ou marcar recomendações.
- `otimizacoes.py`: lista fechada de quatro ajustes (Visão de Tarefas, segundos no relógio, alinhamento, histórico de pesquisa do Explorador). Preferências da conta interativa, verificação de edição/build, proteção contra políticas preexistentes e PCs gerenciados, diário atômico por SID em Dados, releitura e bloqueio de conflitos externos. Não força Explorer, serviços, segurança, reinício ou promete ganho de desempenho. As três preferências do Explorer são detalhes de implementação, não uma API pública estável; validar efeito no Explorer nativo na etapa 08. Segundos limitados conservadoramente à 23H2 ou posterior; mostrar segundos pode consumir mais energia.
- Recomendações do Iniciar e dicas/notificações permanecem nas páginas oficiais; não usar flags internas sem contrato seguro. Bloqueio de instalação de apps sugeridos por política restrito a edições compatíveis (não Pro); não implementar alteração de máquina nesta etapa. Referências: [Microsoft — barra de tarefas](https://support.microsoft.com/pt-br/windows/experience/personalization/customize-the-taskbar-in-windows), [Microsoft — política Experience](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience), [Microsoft — política ADMX WindowsExplorer](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-windowsexplorer), [preferências Explorer](https://ccmexec.com/2021/10/modifying-windows-11-start-button-location-and-taskbar-icons-during-osd-autopilot/).
- Inicialização: cartões compactos com ícones locais existentes, resumo de estados, pesquisa/filtro, comandos elididos, interruptores e descarte. A revisão informa registrar/suspender; não inventa impacto de boot e não modifica StartupApproved, HKLM, tarefas ou serviços. Demais entradas preservam o gerenciador nativo. Energia, jogos, avaliação de desempenho e a fila de verificações continuam acessíveis na segunda aba, com seus mecanismos e confirmações existentes.
- Verificação local: `testar_otimizacoes.py` (Registro simulado, ausência original, reversão, conflito, proteção da conta, política não suportada/preexistente, erro de gravação, diário corrompido, UI Qt real, seleção, filtro, cancelamento, tema claro/escuro, 1280×720 e 850×600), `testar.py` (77 ações e fluxos simulados), `testar_painel.py` (navegação e painel). Capturas inspecionadas; ações de aplicação/descarte permanecem no topo. Incluído na validação visual existente. Validação nativa de efeitos reais ainda pendente na etapa 08.
- Sem alteração da versão, dependências, manifesto, protocolo incremental ou release. Reversão central integra os registros existentes e o novo diário na etapa 07.

## Etapa 05 — Programas, WinGet e resíduos

- `gerenciar_apps.py`: mesma gestão integrada com três abas, cartões de contagem por fonte (não consultado ≠ zero), lista com ícones, painel de detalhes (versão, fabricante, tamanho estimado, data e local quando disponíveis), pesquisa, marcar visíveis, descarte, total incluindo seleções fora do filtro. Falha do WinGet não remove o inventário independente; consultas com prazo e coleta dos caminhos de ícones no worker. Não indica que todos os programas estão atualizados quando nenhuma atualização foi identificada.
- A atualização/desinstalação continua no WinGet por ID exato; IDs ambíguos ou inválidos ficam indisponíveis e a identidade/versões são reconsultadas antes da execução. Uma confirmação; progresso por pacote efetivamente processado e interrupção dos próximos itens (nunca termina o instalador em curso). Reconsulta após a ação. A alternativa oficial do Windows permanece para programas não identificados pelo WinGet. Referência: [Microsoft — winget upgrade](https://learn.microsoft.com/windows/package-manager/winget/upgrade) e [winget list](https://learn.microsoft.com/pt-br/windows/package-manager/winget/list).
- `selecao.py`: mantém catálogo aprovado em duas colunas, incluindo Ver mais, ícones locais e cache; a pesquisa passa a encontrar também os itens extras sem expandir tudo antes. Indicação de seleção inclusive fora do filtro e requisições opcionais de ícones oficiais limitadas aos cartões visíveis, sem bloquear a interface. Resultados remotos com ID ambíguo não são oferecidos para executar.
- `apps_nativos.py`: mesmos mecanismos e allowlist de pacotes opcionais; resumo e categorias distintas, bloatware como sugestão e nunca como remoção automática, seleção múltipla restrita aos visíveis, progresso indeterminado quando não há medição. Acesso também pelo gerenciador, sem duplicar motor. A consulta/remoção permanece na conta atual, sem provisionamento/global. Referência: [Microsoft — Get-AppxPackage](https://learn.microsoft.com/en-us/powershell/module/appx/get-appxpackage).
- `residuos.py`: prévia integrada com cartões, tamanho parcial identificado, caminho integral e bloqueio visual de pastas cuja identidade não foi confirmada. A revisão única lista os alvos antes de enviá-los à Lixeira; mantém revalidação do inventário/identidade no motor existente. Acesso também pela aba Informações quando WinGet está indisponível; não há exclusão automática.
- `testar_programas.py`: Qt real, dados simulados, claro/escuro, 1040×590 e 850×545, seleção explícita, filtro, cancelamento, IDs/versões, consultas independentes, nativos e bloqueio de resíduos. Capturas inspecionadas. `testar.py` (77 ações e fluxos simulados), `testar_modularizacao.py`, `testar_incremental.py` (8 testes) passaram localmente. O teste foi incluído na validação visual existente; efeitos nativos, instalações/desinstalações e conferência final no Windows ficam para etapa 08. Sem execução de operações destrutivas reais.
- Nenhum número de versão, empacotamento, dependências ou protocolo incremental alterado; compatibilidade direta a partir de 1.3.13 preservada. Sem compilação ou publicação intermediária.

## Etapa 06 — Diagnóstico, Sistema, Rede e Manutenção

- `consulta_componentes.py` e `integradas.py`: painéis de segurança com estados independentes do Defender, definições e idade de verificações; abas de firewall e histórico de ameaças. Valores ausentes não sinalizam proteção, nem a ausência de detecções certifica a saúde do PC. Verificações e atualização de definições exigem autorização; consultas não iniciam reparos.
- Consultas de dispositivos, serviços, tarefas, recursos opcionais, eventos, confiabilidade, processos e conexões TCP ganham filtros, contadores, detalhes da seleção no mesmo painel e exportação dos campos completos. Rotas têm famílias IPv4/IPv6, rastreamento explícito e status independente; estatísticas exibem contadores acumulados por adaptador, não velocidade estimada.
- Som e adaptadores mantêm os cartões aprovados, com contadores, estados e progresso indeterminado. Informações de rede preservam seleção de interface e detalhes. Histórico do Windows Update distingue conclusão com erros, falha e cancelamento; instalação/controle avançado continuam nas ferramentas oficiais quando não há alternativa integrada validada. Fontes: [Microsoft — Defender](https://learn.microsoft.com/powershell/module/defender/get-mpcomputerstatus), [Microsoft — resultados WUA](https://learn.microsoft.com/pt-br/windows/win32/api/wuapi/ne-wuapi-operationresultcode).
- Hardware mantém um único acesso aos detalhes completos; consulta ao registro e limpeza completa usam o cabeçalho compartilhado e os estados visuais aprovados. Limpeza mantém seleção única, categorias complementares optativas, Prefetch desmarcado e proteções existentes. DISM/SFC, fila de manutenção, atualizador e motores de armazenamento não foram modificados.
- `testar_consultas_visuais.py`: Qt real, dados simulados, 16 capturas em tema claro/escuro (850×545 e 960×560), filtros, exportação, estados ausentes/falhas, seleção, autorização e bloqueio concorrente. Corrigida sobreposição transitória após reconstrução dos cartões. Regressões locais `testar.py` (77 ações), `testar_consultas_windows.py` (11 testes), `testar_manutencao_unificada.py`, `testar_incremental.py` (8 testes) e `testar_modularizacao.py` passaram. Incluído na validação visual existente; efeitos reais no Windows serão verificados na etapa 08.
- Sem nova versão, compilação, publicação, dependências ou alteração de protocolo incremental. Preservada a atualização direta desde a 1.3.13; armazenamento, ferramentas restantes e reversão seguem na etapa 07.

## Etapa 07 — Armazenamento, Ferramentas e Reversão

- `reversao.py`: página integrada, consulta explícita assíncrona e quatro origens independentes: preferências do Windows, políticas locais, privacidade e inicialização. Não cria novo diário. Mostra valores originais, registros indisponíveis/conflitantes e restaura somente o item ou conjunto de políticas revisado, mediante uma confirmação. Os motores existentes continuam responsáveis pela gravação, revalidação de identidade/conta, valores, conflitos e rollback quando aplicável; o histórico atual recebe somente o resultado da operação. Não promete desfazer exclusões, limpeza, formatação ou operações sem registro. A restauração de ajustes invalida o cache do painel de otimização; bloqueada enquanto houver escolha pendente ou manutenção ativa.
- `armazenamento.py`: todas as unidades locais acessíveis, cartões, capacidades das unidades listadas (não de discos físicos), barras, escolha explícita de unidade/pasta e parâmetros existentes. A análise permanece somente leitura e cancelável; relatório com contadores, abas de arquivos grandes/pastas vazias/duplicados, limites de exibição, cópia/exportação. A API textual anterior continua disponível. Montagens remotas e mídia não suportada são recusadas. Saúde dos discos consulta primeiro os contadores nativos, sem exigir Smartmontools; SMART opcional em aba separada, somente após autorização explícita.
- `integradas.py`: mapa de discos em duas colunas, filtro de disco sem mudar a identidade da partição selecionada, estado e alvo visíveis, atualização invalida a seleção e falhas invalidam geometria/partições antigas. Formatar/excluir/redimensionar continuam restritos a VHD/VHDX GPT NTFS de teste, com identificação do alvo e revalidação existente antes do comando. Sem liberação de discos reais. Otimização mantém Optimize-Volume com seleção múltipla e escolha de operação pelo Windows conforme a mídia. Referências: [Microsoft — Optimize-Volume](https://learn.microsoft.com/powershell/module/storage/optimize-volume), [Microsoft — Get-PartitionSupportedSize](https://learn.microsoft.com/powershell/module/storage/get-partitionsupportedsize).
- QR offline em dois painéis, resolução fechada e invalidação da imagem ao editar; busca indexada preservada, novos cabeçalhos e indicador indeterminado enquanto indexa; identificação de bloqueios mantém consulta somente leitura. Mídia, Tor e ferramentas externas opcionais usam componentes visuais comuns e mantêm as autorizações/links oficiais. DirectX mantém o painel aprovado da versão anterior. Recuperação proprietária de arquivos e autenticidade de armazenamento permanecem projetos isolados; o acesso existente ao WinFR permanece.
- `testar_armazenamento_reversao.py`: Qt real, dados simulados, 16 capturas em dois temas e três capturas de ferramentas opcionais sem execução. Confirmação/cancelamento, conflitos, conta alterada, diário modificado, ausência original, revalidação de partição, duas unidades, falhas de consulta, geração QR e relatório somente leitura. Regressões locais `testar.py` (77 ações), `testar_consultas_windows.py` (11 testes), `testar_manutencao_unificada.py`, `testar_incremental.py` (8 testes), `testar_modularizacao.py`, `testar_otimizacoes.py` e `testar_novidades.py` (simulação de winreg no Linux) passaram. Incluído no workflow visual existente; as consultas reais e efeitos Windows 11 ainda serão validados na etapa 08.
- Sem nova versão/compilação/publicação, mudança de dependências ou protocolo. Preservado o salto direto desde 1.3.13. A validação nativa de partições permanece limitada a VHD descartável.


## Etapa 08 — Auditoria e regressões da modernização

- Atualização incremental: protocolo 1 preservado. Recusa protocolo booleano, grafias conflitantes de diretórios e nomes de dispositivos; leitura limitada do ponteiro A/B. Cancelamento observado também durante a comparação e no final da preparação, e na entrega Qt antes de ativar. Resposta GitHub malformada não inicia download. Hashes, isolamento das gerações, Dados/Ferramentas e mecanismo de ativação preservados.
- Segurança e concorrência: executáveis opcionais salvos precisam corresponder à ferramenta e estar em unidade local; persistência atômica. Cabeçalho PE não autentica fornecedor; continua necessária procedência confiável. Busca valida unidade e pais antes de acessar o arquivo/ícone, mantendo os ícones por extensão. Reversão bloqueia edição de ajustes concorrente; chave desconhecida não derruba a transação.
- Desempenho: histórico de até 500 linhas filtra uma vez ao carregar (em vez de até 125.250 verificações de linhas). Relatório de duplicados continua contando todos os grupos, limitando a apresentação agregada a 5.000 caminhos; análise continua somente leitura.
- Verificação local: sintaxe de 79 módulos e YAML; 14 scripts de regressão (incluindo 10 testes incrementais, 11 de consultas, 6 NTFS/SQLite e um nativo pulado no Linux); teste adicional de auditoria com widgets reais e simulações. Os testes de visual renderizam widgets Qt em tema claro/escuro e diversos tamanhos, com WinReg simulado quando necessário. Referências: https://learn.microsoft.com/windows/win32/FileIO/naming-a-file e https://github.com/pypa/pip-audit.
- Benchmark sintético local: 5.000 arquivos, 0,025 s para indexar, mediana 0,633 ms e P95 0,728 ms para consultar. Não equivale a disco real/MFT/USN ou a uma medição no computador do usuário.
- Validação Windows automatizada sem compilação incluída na branch de modernização; inclui dependências isoladas com pip-audit, capturas, NTFS nativo e consultas de leitura. O candidato final repetirá as regressões e a auditoria de dependências antes de compilar/publicar. O runner não substitui Windows 11 de consumidor. Efeitos administrativos e migração real dos binários antigos ainda requerem validação; não executar operações destrutivas em discos físicos. Assinatura Authenticode continua adiada por decisão do proprietário.
- Etapa 09: somente uma atualização oficial após aprovação das regressões, com migração direta de até três versões estáveis anteriores elegíveis a partir de 1.3.13. Nenhuma versão intermediária, compilação ou publicação nesta etapa.
- A primeira validação nativa revelou uma coluna em vez de duas na grade de cartões (viewport lógico estreito). Correção no componente compartilhado, sem remover a asserção original: duas colunas compactas a partir de 360 px úteis, uma em dimensões menores; novo teste verifica ambos os tamanhos. A validação reúne falhas independentes em uma execução, sem ignorá-las.
- Execução 8 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51336666125): grade corrigida, cinco das sete suítes de capturas aprovadas; regressões de segurança, 77 ações, manutenção, 10 testes incrementais, 11 consultas e 7 testes NTFS/SQLite (incluindo MFT/USN nativo) aprovados. pip-audit sem vulnerabilidades conhecidas nas dependências instaladas; consultas reais de som/rede aprovadas. Benchmark sintético Windows: 0,298 s para 5.000 arquivos; mediana 2,827 ms, P95 3,316 ms. Foram identificados dois problemas no ambiente de teste: a tela virtual limitou geometria ao trocar tema; a tradução automática de “Não informado” fez a asserção em português falhar. O teste de dimensões exatas usa plataforma Qt offscreen em Windows, com as mesmas asserções; o teste de consultas fixa PT-BR, como já fazia o teste visual geral. Os demais testes seguem com plataforma Windows nativa. Não houve compilação ou operação destrutiva.
- Execução 9 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51337441165): consultas visuais aprovadas; seis das sete suítes de capturas passaram. Restou crescimento involuntário da janela ao mostrar Ferramentas em 1024×650 (1032 px de largura efetiva), mesmo em offscreen. O layout principal deixa de impor mínimos transitórios das páginas; mínimo explícito de 850×545, com rolagem vertical própria. As asserções de dimensões e ausência de rolagem horizontal foram mantidas; testes locais de painel e 77 ações/fonte ampliada aprovados.
- Execução 10 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51338098333): dimensões exatas passaram até a página de Reversão, onde surgiu rolagem horizontal em 1024×650. A grade de reversão passa a empilhar cartões abaixo de 800 px de conteúdo; títulos dos cartões podem quebrar linha. Duas colunas preservadas na janela ampla. Testes locais de painel e armazenamento/reversão aprovados; regressões e dependências Windows passaram novamente. A revalidação da última correção permanece condição para a etapa 09.
- Execução 11 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51338686651): a Reversão passou; o painel parou na página Sobre em 1024×650 por causa da descrição longa sem quebra de linha. Todos os demais grupos visuais, regressões, auditoria e consultas reais do Windows passaram. A descrição agora quebra linhas sem ocultar conteúdo. O teste do painel acumula falhas da matriz completa, incluindo fontes ampliadas, e registra capturas reais de Sobre em 850×600 nos dois temas. No Linux/Qt, painel e regressão das 77 ações passaram. A validação de navegação isolada verifica painel e regressão no Windows sem repetir auditorias de módulos inalterados; alterações fora do escopo ou despacho manual mantêm a validação ampla. A validação integral da publicação não foi modificada.

- Execução 12 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51347471325): regressão funcional aprovada; a matriz completa revelou larguras mínimas excessivas em Início e Otimização compactos, mais Reversão e Sobre com fonte ampliada. Métricas usam o mínimo real de seus cartões, títulos longos quebram linha, controles se empilham conforme o espaço e o conteúdo, inclusive após atualização da lista. Asserções intactas. A validação focada inclui os três painéis afetados e as 77 ações; não repete auditoria de dependências inalteradas. Nenhuma publicação até aprovação.

- Execução 13 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51348421005): Otimização e Reversão corrigidas; os testes específicos passaram. Restaram a altura inicial e dois limites de largura com fonte ampliada (Início e Sobre). Títulos de telemetria agora têm reticências com valor integral no tooltip, preservando cinco cartões na janela ampla; rodapé da análise empilha na largura compacta; links de Sobre usam títulos mais curtos, com o destino original preservado. O diagnóstico do teste informa os componentes que impõem larguras e os valores de rolagem.

- Execução 14 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51348876847): passou toda a matriz exceto 21 px de rolagem horizontal no Início em 850×600 com fonte ampliada. A janela ampla e a página Sobre passaram; Otimização, Reversão e regressões também. A grade de telemetria agora respeita as políticas de encolhimento dos rótulos e calcula colunas compactas a partir das medidas dos cartões, sem alterar as cinco colunas amplas. O rodapé empilha status e atualização em largura compacta.

- Execução 15 (https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51349318463): **aprovada**. Painel em 13 páginas, claro/escuro, 1280×720, 1024×650 e 850×600, fonte ampliada, Otimização, Armazenamento/Reversão e regressão das 77 ações. A etapa 08 termina sem compilação; a publicação validará o candidato integral.

## Etapa 09 — Candidato 1.4.0

- Uma única publicação, sem novos intermediários: revisão visual e funcional integral, auditoria das dependências, geração do instalador/manifesto uma vez, migração real de até três versões estáveis elegíveis (base 1.3.13), validação de hashes e publicação atômica dos arquivos do atualizador. A release só se torna pública quando todos esses testes e verificações passam. Sem assinatura Authenticode independente; testes manuais no Windows 11 do proprietário após atualização.

**1.4.10:** Gerenciar discos e Otimizar discos retirados por decisão do proprietário; inventário somente leitura, análise, reparo, saúde e autenticidade permanecem.

**1.4.11:** novos utilitários: conversor e renomeação em lote em Ferramentas, vizinhos IPv4 em Rede e teste de teclado/mouse em Diagnóstico. Critérios e limites em PLANEJAMENTO-1411.md.
