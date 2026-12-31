# Revisão preventiva global de apresentação — base 1.4.31
Base: commit 363198627d3e0e3be2958f625d452ab14953fcec. Preparação local; revisão estática da árvore completa e dos módulos Python não pertencentes à suíte `testar_*`, com testes selecionados. Não representa homologação visual em Windows.

## Referências
- [TCPView (Microsoft Sysinternals)](https://learn.microsoft.com/en-us/sysinternals/downloads/tcpview): separa processos, endpoints, protocolos e estados. Usar o princípio, não copiar sua interface.
- [Get-NetTCPConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection), [Get-NetUDPEndpoint](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-netudpendpoint): campos retornados pelos cmdlets existentes; UDP não possui estado de conexão TCP.
- [Qt Model/View](https://doc.qt.io/qt-6/model-view-programming.html), [QHeaderView](https://doc.qt.io/qt-6/qheaderview.html): listas estruturadas, seleção e dimensionamento das colunas; usar os componentes Qt já adotados, sem dependências adicionais.
- `docs/MODERNIZACAO.md` e `AGENTS.md`: manter cartões, paleta, controles e leiautes aprovados; rolagem interna, detalhes sob demanda.

## Fichas de correção
| Local | Causa / falha conhecida | Solução / limites e segurança | Critério de aceitação |
| --- | --- | --- | --- |
| Proteção / Portas e conexões | Inventário transformado em texto, TCP e UDP misturados, IPv6 ilegível, perfis em inglês | Cartões dos três perfis, listagem por aplicativo/protocolo/portas/endereço/estado, filtro local, aba de regras e detalhe selecionado. Mantém amostra 300 TCP/200 UDP/24 regras, classificação existente e relatório integral. Não consulta DNS, não realiza varredura externa, não bloqueia tráfego. Estado ausente não é saudável. | Filtrar sem reconsultar; IPv6 integral; UDP e escuta sem destino fictício; perfil ausente explícito; risco só do motor; erro parcial visível. |
| Proteção / Alterações | Eventos 5007 concatenados | Data/categoria, filtro e detalhes da seleção; preservar mensagem integral, sem atribuir autor ou tratar alteração como malware. Até 100 em 30 dias, sem novas consultas. | Seleção, filtro e cópia correspondem exatamente aos dados de origem. |
| Rede / diagnóstico | Nove campos concatenados em console | Cartões adaptados ao tema com valores selecionáveis e ausência explícita. Nenhum novo teste de rede nem chamada ao M-Lab. | Valores consistentes, legíveis e rolagem restrita ao conteúdo. |
| Saúde dos discos | Campos SMART concatenados | Tabela Informação/Valor, tooltips, exportação original, SMART opcional preservado com confirmação existente. | Informações longas recuperáveis; falha de exportação clara; não executar SMART na mera abertura. |
| Armazenamento / duplicados | Grupos e caminhos em bloco de texto | Grupos em lista filtrável com tamanho lógico e quantidade, caminhos selecionados; campo estruturado adicional sem alterar relatório, limites de 500 grupos/5000 caminhos ou algoritmo de hash. | Cópia integral preservada, distinguir pesquisa não selecionada e resultado vazio, nenhum arquivo removido. |
| Histórico e saída genérica | Avisos curtos e relatórios longos apresentados como console | Estado do histórico em diálogo de resultado existente; aviso curto em cartão; saída extensa nos detalhes técnicos, com cópia/exportação e relatório energético preservados. Senhas Wi-Fi permanecem exibidas somente no fluxo de consentimento existente, sem histórico. | Sem perda de texto, de estado ou de ação; não duplicar confirmação. |

## Auditoria do restante
`integradas.py`, `dispositivos.py` e detalhe da Proteção já exibem listas e evidência após seleção; manter a área técnica de seleção (não é a saída bruta inicial). `midia.py` usa acompanhamento de log operacional; `tela_atualizacao.py` apresenta notas de versão; `utilitarios.py` contém entrada textual. Esses usos são legítimos e não devem virar tabelas artificiais. Confirmações de segurança, arquivos selecionados, teclado/mouse, programas, busca, recuperação, limpeza, armazenamento, diagnóstico e páginas aprovadas mantêm suas ações e desenho. A revisão estática não garante ausência de erros de DPI, fonte, corte ou tema; capturas reais são necessárias.

## Validação
- Preparado em um único lote, sem modificação remota. Sintaxe Python e `git diff --check`; regressões de precisão ampliadas em `testar_protecao_precisao.py` (dados simulados, nenhum comando administrativo).
- `testar_consultas_visuais.py`: filtros, seleção, ausência, capturas dos novos relatórios em claro/escuro, dados simulados e widgets reais. Executar no GitHub Actions Windows existente após autorização, analisar artefatos de captura e testar regressões. PySide6 não instalado localmente; não alegar aprovação visual antes disso.
- Preservar testes da versão anterior e fluxo incremental de atualização. Só alterar versão/publicar após validação.

- Revisão de retomada: a base remota foi conferida por hashes. O fluxo Windows inclui a suíte de precisão e exporta as capturas de consultas; acrescentadas verificações do contrato de duplicados, histórico e expansão de relatórios. Validar o candidato 1.4.32 em branch de homologação sem publicar.
