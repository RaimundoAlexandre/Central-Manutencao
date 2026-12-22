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

## Validação Windows finalizada
- Execução 16: https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51179460447 — sucesso, candidato do commit acb49a7d9721d1cb931c2120146c482b37563cab. O limite superior do Qt 6.12 aplicado depois não altera os pacotes efetivamente testados (Qt 6.12.1).
- 88 ações de interface simuladas, responsividade com fonte maior, regressões funcionais, 7 testes incrementais e 7 testes NTFS/SQLite aprovados (inclusive acesso nativo MFT/USN).
- Dependências: PySide6-Essentials 6.12.1, PyInstaller 6.22.3, psutil 7.2.2, qrcode 8.3.1 e Send2Trash 1.8.3, além das transitivas. pip-audit não reportou vulnerabilidades conhecidas no ambiente analisado.
- Benchmark no runner Windows, 5.000 arquivos sintéticos: indexação convencional 0,262 s; consulta mediana 1,945 ms; P95 2,112 ms; índice 1.941.504 bytes. Não representa a velocidade de toda uma unidade nem o desempenho em máquinas de usuários.
- Candidato compilado (307 arquivos, 271 blobs); manifesto verificado. Instalador oficial da 1.3.4 validado pelo SHA-256, preparação pelo protocolo original e ativação usando o auxiliar binário original aprovadas. Dados e ferramentas preservados.
- Ainda não executados: SMART/WinFR em equipamento real, testes manuais de operações administrativas, teste em Windows 10 de consumidor e medição em discos de usuários. Sem assinatura Authenticode conforme decisão do proprietário. Sem nova publicação; a release futura deverá repetir as verificações com sua versão definitiva.

## Modularização da interface
- `central.py` passa a ser apenas o ponto de entrada (38 linhas); `janela.py` agrega os módulos.
- Estilo e paleta em `tema.py`; componentes reutilizáveis em `componentes.py`; navegação em `navegacao.py`; monitoramento em `dashboard.py`; histórico em `historico.py`; detalhes em `detalhes.py`; diálogos em `visual.py`; operações em `operacoes.py`.
- Comparação AST confirmou equivalência dos 32 métodos originais (recompondo a montagem da interface), 6 componentes, estilo, seções e bloco de inicialização. O ponto de entrada, a versão e o protocolo incremental permanecem os mesmos.
- Execução Windows: https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51181332960 — todas as etapas aprovadas: dependências, composição modular, regressão da interface e mecanismos, candidato compilado e migração com o instalador real da 1.3.4.
- Comentários explicativos adicionados após a validação, com equivalência AST da versão testada; convenções futuras documentadas no AGENTS.md. Nenhuma versão publicada. A inspeção manual em um computador do usuário continua pendente.
