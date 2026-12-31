# Proteção — preparação para 1.4.30
Base GitHub: 2f881f8995bb317abbbb1357ac4b5c6122f0e716 (1.4.29). Patch de preparação, não publicado.
## Pesquisa preventiva e critérios
- Windows Search isola manipuladores de protocolo nos hosts e o SearchIndexer inicia/reinicia esses processos. O host pode carregar código de terceiros; assinatura não certifica seu comportamento.
  - https://learn.microsoft.com/en-us/windows/win32/search/-search-indexing-process-overview
  - https://learn.microsoft.com/pt-br/windows/win32/search/-search-ws-protocolhandlertesting
- Authenticode nativo, inclusive assinaturas de catálogo: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-authenticodesignature?view=powershell-5.1
- Exemplos públicos de argumentos (observações, não garantia da Microsoft): https://learn.microsoft.com/en-us/answers/questions/2628305/searchprotocolhost-exe-using-100-cpu e https://www.forensicfocus.com/forums/general/downleveldaemon-and-usgthrsvc/
- Máquina do usuário: assinatura de SearchProtocolHost.exe em System32 retornou Valid, CN=Microsoft Windows, O=Microsoft Corporation. Linha de comando e processo pai ainda não confirmados. Não se presume que o formato observado em outras máquinas esteja presente.
## Alterações preparadas
- Revisão isolada por referência temporária no SearchProtocolHost é descartada somente se o formato conhecido de parâmetros, caminhos System32, identidade e idade do pai SearchIndexer, assinatura Microsoft válida de ambos, hashes sem IOC e impressão de identidade dos arquivos forem conferidos; processos revalidados após consulta de assinatura. Sem exclusão permanente ou cache entre auditorias. Ameaças ativas do Defender ou consulta indisponível impedem descarte. Qualquer falha, variante desconhecida, arquivo alterado, sinal adicional ou hash conhecido mantém evidência.
- Mantém orçamento de candidatos; verificação complementar limitada a duas imagens (cada uma até 4 MiB), quatro hosts, máximo de oito identidades e um PowerShell com timeout de 12 s. Assinatura apenas na análise sob demanda, sem mudança no monitor de 60 s. Não envia arquivos/hashes a serviços externos; a verificação de confiança do Windows pode consultar sua infraestrutura de certificados.
- Quatro cartões de risco com contagem/filtragem e cores distintas nos dois temas, indicadores na tabela, detalhes/ações agrupados, caminho completo preservado. Filtro não altera alerta global, autorização ou evidência. Clique novamente retorna a todos. Revisões nunca contam como ameaça confirmada. Não acrescenta janela modal.
- Resposta mantém contrato de quatro campos; registra apenas chaves de revisões efetivamente revalidadas para não ressuscitá-las durante análise parcial. Restantes evidências anteriores preservadas.
## Validação e implementação
- Testes de precisão Python passaram localmente: contexto válido e inválido, assinatura inválida/terceiros, timeout, PID reutilizado, informação Defender indisponível/ameaça ativa, IOC, ausência de hash, correções existentes.
- Compilação sintática e git diff --check passaram. Testes de interface preparados (filtro, seleção, totais, tema e resultado parcial), não executados neste ambiente sem PySide6/Windows.
- Após autorização: conferir novamente base remota e aplicar patch em lote, alinhar versão/changelog à rotina já existente, executar GitHub Actions com testes e captura escuro/claro; release somente se verde. Validar no Windows real a linha de comando capturada e se o falso positivo desaparece; se o formato diferir, revisar evidência antes de ampliar a gramática.
