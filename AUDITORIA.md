# Auditoria técnica — preparação da próxima versão

Escopo: revisão estática dos fluxos de manutenção, dados, atualização, buscas, ferramentas externas, interface, build e publicação; testes locais não destrutivos. A versão pública permanece 1.3.9.

## Ajustes aplicados
- Atualização: gerações independentes (reutilização por cópia local, sem download adicional), verificação de arquivos inesperados, manifesto e nomes reservados, preparação protegida pelo mutex de ativação e descompactação em blocos com limite e hash.
- Busca: SQLite somente leitura nas consultas, esquema não confiável desativado, recusa redirecionamento do índice e arquivos auxiliares; evita repetir a leitura de um diário inválido antes da reconciliação. Tempo de pesquisa inclui a prévia.
- Ferramentas: caminhos de executáveis externos explicitados antes do uso elevado; SMART mantém diagnóstico nativo ao cancelar; WinFR não procura executáveis em PATH arbitrário.
- Resíduos: inventário incompleto interrompe a análise; identidade e modificação da pasta são reconferidas antes de encaminhar à Lixeira.
- Arquivos grandes/duplicados: cancela entre diretórios, confere identidade do arquivo aberto e limita a memória da lista de apresentação de maiores arquivos e caminhos exibidos.
- Build: verificação de regressão de interface adicionada à etapa de publicação, além dos testes NTFS, integridade e migração existentes.

## Validação e limites
- Local: 7 testes incrementais, 6 regressões NTFS/SQLite e manutenção unificada simulada; sintaxe Python, YAML e diferenças Git verificados.
- Pendente: GUI/Qt no Windows, chamadas nativas NTFS, SMART/WinFR, medição de desempenho real, migração de binários desde 1.3.4 e testes manuais dos fluxos administrativos. Nenhuma operação administrativa real foi executada nesta auditoria.
- O protocolo de manifesto permanece 1; versões já distribuídas usam seu próprio atualizador durante a primeira migração. As novas proteções do atualizador passam a valer quando a nova versão está instalada.
- O aplicativo portátil continua executando elevado e depende da integridade de sua pasta e das ferramentas escolhidas. Confirmação de origem e SHA-256 não equivalem a assinatura de código; não houve auditoria de vulnerabilidades de versões das dependências nem implantação de assinatura Authenticode. São pontos de segurança para uma etapa posterior, sem alterar a localização portátil ou o modelo de distribuição nesta revisão.
