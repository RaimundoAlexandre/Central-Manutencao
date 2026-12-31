# Ficha preventiva — Eventos e teclado internacional
Base inspecionada: eab4c36b49019530baf2b60721578e7c453129dd. Preparação sem alterações no GitHub.

## Eventos
- Causa: a consulta retorna os últimos 200 registros do log System. Um evento histórico não comprova uma falha atual; o ID precisa da origem. A tela genericamente lista e exporta sem interpretar a causa.
- Solução: preservar os cinco campos de apresentação/CSV, capturar o dado estruturado param1 dos eventos SCM 7031/7034, consultar o serviço específico e habilitar Corrigir somente com falha confirmada e alvo elegível. Não interpretar texto localizado como comando.
- Reutilização: consultar("Serviços"), wrapper ps, Tarefa, botões e barra indeterminada. Cronômetro real durante o trabalho; bloquear seleção e correção concorrentes.
- Limites deliberados do primeiro lote: recuperação de Spooler, Audiosrv e AudioEndpointBuilder apenas se automáticos e parados. Não mudar inicialização, não reiniciar serviço ativo, não iniciar se dependência parada, não limpar histórico. Confirmar alvo; reler estado antes e depois. Running é somente confirmação imediata da atividade, não da causa raiz.
- Para eventos de disco, Kernel-Power e Windows Update, explicar investigação, preservar ID/origem e orientar para ferramentas existentes. Não disparar SFC, DISM, CHKDSK ou reset de rede sem evidência. Outros eventos não têm correção automática neste lote.
- Referências: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.diagnostics/get-winevent?view=powershell-5.1 ; https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-service?view=powershell-5.1 ; https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/event-id-41-restart ; https://learn.microsoft.com/en-us/troubleshoot/windows-server/backup-and-storage/troubleshoot-data-corruption-and-disk-errors ; exemplo do XML de 7031 no mapa EvtxECmd em https://dfirhub.com/eventlogs/system/7031 . Verificar param1 em eventos reais de 7031/7034 no Windows antes de publicar.
- Aceitação: serviço em execução não habilita Corrigir; alvo ausente/ambíguo, manual/desabilitado, desconhecido ou fora da lista não habilita reparo; uma seleção não afeta outra; falha, dependências e timeout não viram sucesso. Preservar filtro/CSV e capturas em tema claro/escuro.

## Teclado Internacional
- Causa: só existe o mapa ABNT2, com 107 posições, incluindo códigos 86/115/126 extras; o usuário utiliza Estados Unidos (Internacional), KLID 00020409.
- Referência oficial: https://learn.microsoft.com/pt-br/globalization/keyboards/kbdusx . O layout lógico do Windows não comprova a geometria física do hardware.
- Solução: segunda instância do mesmo widget de teste, 104 posições ANSI, com símbolos e teclas extras corretos e Enter/barra invertida na fileira apropriada, contador/reset próprios. Seleção explícita, sem alterar layout do Windows. A aba Mouse mantém Raw Input apenas quando selecionada; não usar índice fixo.
- Aceitação: mapas sem duplicatas (107/104), tecla física reconhecida pelo scan code, testes independentes, limpar estados ao perder foco, mouse só registra na própria aba. Conferir teclas mortas/AltGr, Enter principal/numérico e ambas as capturas no Windows. Teclados compactos podem ter menos teclas; atalhos reservados podem não chegar ao aplicativo.

## Lote e validação
Conferir base e diff; aplicar patch integralmente após autorização. Rodar testes de consulta e utilitários no Windows conforme AGENTS.md; não avançar a versão antes da validação e não publicar intermediários. Reutilizar workflows existentes. O preparo local verifica apenas sintaxe, unicidade de scan codes e aplicabilidade do patch; testes funcionais/visuais do Windows pendentes.
