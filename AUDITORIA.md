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


## Continuação — verificação da compatibilidade e dependências
- Código original da tag v1.3.4 conferido pelos IDs dos blobs Git. Teste local executou o atualizador original contra manifesto novo, comprovou download seletivo, integridade e preservação de Dados/Ferramentas; também recusou digest divergente. A ativação binária real continua sujeita à validação Windows.
- Dependências mínimas elevadas a PyInstaller 6.22.1 e PySide6-Essentials 6.12.1, contemplando correções publicadas pelos mantenedores. O formato onedir é preservado. Referências: https://github.com/pyinstaller/pyinstaller/security/advisories/GHSA-9fxf-4qw3-ghmr e https://www.qt.io/blog/security-advisory-cve-2026-131915-qt (também CVE-2026-95611).
- Auditoria automatizada pelo pip-audit, no ambiente exato usado para compilar, sem empacotar o auditor no programa. A publicação deve falhar caso a auditoria falhe. Isso não substitui auditoria de bibliotecas nativas.
- Benchmark sintético local (Linux; 5.000 arquivos): indexação 0,043 s; consulta mediana 0,697 ms; P95 0,824 ms. Não representa velocidade em disco real ou MFT/USN no Windows.
- Assinatura Authenticode adiada por decisão do proprietário; não há certificado disponível.

- Qt 6.12 é a última série com suporte oficial ao Windows 10 (1809 ou posterior). A dependência foi limitada a essa série para não subir automaticamente a uma versão que abandone o Windows 10: https://doc.qt.io/qt-6.12/windows.html
