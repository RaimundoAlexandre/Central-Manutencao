# Redesign WinOptimus — referência aprovada em 31/12/2026

Base do lote: candidato 1.4.32 (5094b70f), CI Windows aprovado, ainda não publicado; a main estável permanece 1.4.31. Referência "Proposta de Redesign do WinOptimus.png", aprovada pelo criador. Reciclar os componentes Qt e os motores existentes, sem indicadores simulados nem novos comandos administrativos.

## Fichas antes da implementação
| Setor | Causa / referência | Solução e limite | Aceitação |
|---|---|---|---|
| Identidade global | Degradês e contornos competem com conteúdo; Qt Style Sheets, `tema.py`, modelos aprovados | Fundo azul-petróleo escuro, planos suaves, seleção azul, acentos ciano/violeta/verde só quando úteis, tema claro equivalente. Sem bibliotecas de pintura extras. | Leitura e foco nos dois temas; componentes já aprovados permanecem legíveis. |
| Início e navegação | Atalhos duplicados e testador difícil de localizar; catálogo estável / referência visual | Marca e navegação compactas; oito atalhos funcionais, categorias recolhíveis, busca global Ctrl+K. Atalho direto para teclado/mouse; manter os IDs e as demais rotas. | Cada atalho aciona o fluxo existente; sem nova consulta automática. |
| Hardware | Grade com linhas chave/valor longas; Qt Grid Layout e inventário CIM existente | Resumo principal e Windows, cartões compactos por componente, relatório completo e exportação preservados. Dados ausentes explícitos; sem inventar imagens do PC ou dados. | Valores originais preservados inclusive múltiplos adaptadores; sem consulta adicional. |
| Programas | Título repetido, linhas pesadas; layout de tabela aprovado | Cabeçalho único, resumo e ações existentes, abas e tabela compactas. | Mesma ordenação, filtros, inventário e ações; sem rolagem externa. |
| Proteção | Texto vago; motor existente e fichas de proteção/visual 1.4.31 | Explicação do escopo, ações nomeadas, risco e evidência distinguíveis. Não é antivírus nem certifica segurança; cobertura incompleta explícita. | Não declarar proteção plena com resultados ausentes; monitor e ações intactos. |
| Otimização | Personalização confundida com desempenho; catálogo e painel de ajustes existentes | Abas de desempenho, inicialização, energia, personalização e privacidade; preferências em um único controlador e revisão global das escolhas. Não anunciar ganho sem medição, nem criar ajustes de registro novos. | Todas as ferramentas acessíveis; alternância preserva seleção; nenhuma gravação automática. |
| Reversão | Cartões esticados e espaço vazio; diário existente | Resumo explicativo e lista compacta por origem com contagens reais; detalhes e confirmações existentes. | Sem restauração automática; indisponível não vira zero; cabeçalhos e ações fixos. |

Referências técnicas reutilizadas: [Qt Style Sheets](https://doc.qt.io/qt-6/stylesheet-reference.html), [Qt Layout Management](https://doc.qt.io/qt-6/layout.html), [Qt Model/View](https://doc.qt.io/qt-6/model-view-programming.html), `docs/MODERNIZACAO.md`, `docs/PLANEJAMENTO_VISUAL_1431.md`. As soluções comprovadas do próprio WinOptimus são a base; nenhuma cópia de interface proprietária.

Validação: sintaxe e diff local; regressões e capturas dos widgets reais nos dois temas via Windows CI, sem publicação intermediária. Revisão manual das capturas antes de liberar.

## Correção de fidelidade — candidato 1.4.34
A 1.4.33 foi rejeitada pelo criador por não reproduzir a composição ilustrada. O padrão oficial é a imagem aprovada, não a anterior folha QSS. Recursos PNG extraídos da própria proposta (sem dados/texto da maquete), com bordas suavizadas, incluídos na pasta `icones/redesign` já empacotada pelo instalador. A arte é decorativa, nunca evidência de configuração ou desempenho. Não há novos motores nem dependências.

| Setor | Correção | Aceitação visual/funcional |
|---|---|---|
| Início | Banner ilustrado, cinco indicadores, análise circular e 8 atalhos; categorias no botão Mais | Comparar proporções, arte, hierarquia e acesso a todas as ações |
| Hardware | PC e Windows ilustrados; seis cartões ordenados, soma de módulos conhecida | Verificar 2 × 8 GB = 16 GB; relatório integral e dados parciais |
| Programas | Métricas coloridas, abas antes dos filtros, ações preservadas | Conferir filtros, ordenação, seleção e ações |
| Proteção | Escudo e quatro cartões de escopo com ações reais; evidências em vista separada | Não certificar segurança; monitoramento e seleção preservados |
| Otimização | Velocímetro, composição de duas áreas, atalhos reais e revisão segura | Não mostrar ajustes inexistentes; abas e seleção mantidas |
| Reversão | Arte de restauração, categorias expansíveis e contagens reais | Abrir registros e revisar cada restauração; nenhuma execução automática |

Validação Windows: reutilizar a matriz e capturas já presentes no teste do painel, com prova de carregamento das seis imagens e cálculo da memória. Publicação bloqueada até comparar capturas renderizadas com a proposta; nenhum resultado visual deve ser afirmado a partir de testes estáticos.

### Segunda validação — correção dirigida
A execução 53047106487 aprovou as regressões gerais e os testes nativos, mas o teste do painel registrou rolagem horizontal com fonte ampliada em Proteção, Reversão e Otimização. As capturas offscreen apresentaram glifos ausentes, portanto não servem como aprovação visual. A correção quebra texto de títulos, calcula as larguras mínimas reais antes de escolher duas colunas e abrevia a ação de restauração sem alterar seu destino. A grade inicial e de hardware ocupa o espaço útil. O teste registra fontes do Windows e comprova os glifos por QRawFont; o fluxo isolado seleciona renderizador legível antes de executar só os testes afetados, sem compilação dos motores nem publicação.

### Conferência das capturas após a validação isolada
Execução 53048760075: os seis testes direcionados passaram e as fontes foram renderizadas corretamente nos dois temas. A inspeção mostrou oportunidades de aproximação visual: reduzir a distância entre ícone e texto, reforçar tipografia e limpar o fundo das artes de contorno. A geometria é relativa à área útil, não a coordenadas fixas: cards equivalentes dividem o espaço; Início 50/50; Hardware 2/3 + 1/3; Proteção, Desempenho e Reversão 40/60, com empilhamento quando a soma das larguras mínimas não cabe. Aplique os limites de legibilidade, mantendo scroll interno onde necessário. A validação seguinte se restringe ao painel geral e aos fluxos de programas e reversão tocados nesta revisão visual.

A execução 53049335844 aprovou painel, programas e reversão, incluindo inventário preenchido e rolagem interna. Revisão de captura identificou somente um ícone nativo duplicado em Desempenho e alinhamento vertical do pictograma de Hardware; o último ajuste usa uma única representação por ação e centraliza o pictograma. O fluxo isolado agora restringe regressões adicionais aos arquivos atingidos; a matriz do painel permanece obrigatória.

### Refinamento de acabamento (base 99135c5)
Validação 53049634992 aprovada; criador reconheceu melhora, mas pediu aproximação da composição original. As capturas mostram cartões uniformemente esticados, títulos de hardware pouco destacados, acentos dispersos e ações principais pouco evidentes. Reutilizar Qt/QSS e os layouts aprovados acima; sem alterar comandos, consultas, arquivos persistentes ou atualizar dependências.

| Setor | Correção e limite | Aceitação |
|---|---|---|
| Identidade | Contraste entre fundo e cartões com luz concentrada na borda superior; seleção e ações principais em azul; tema claro equivalente. Aplicação restrita aos seis setores. | Foco, seleção, desabilitados distinguíveis nos dois temas. |
| Início | Cinco indicadores com pictograma, título, valor e histórico real; equilibrar banner, anel e atalhos. | Sem novas fontes de dados; análise e oito atalhos intactos. |
| Hardware | PC/Windows com arte maior, dados agrupados e títulos em destaque; alinhar topo da grade. | Inventário integral, sem inventar capacidade ou velocidade. |
| Programas | Acentos por métrica, cabeçalho de tabela azul, ações compactas e coloridas quando habilitadas. | Mesmas colunas, filtros e ações; sem scroll externo. |
| Proteção | Bloco principal e quatro cartões com distância consistente; escudo decorativo neutro/alerta quando a auditoria não confirma resultado satisfatório. | Nunca marcar estado desconhecido como seguro; ações e evidências mantidas. |
| Otimização/Reversão | Compactar composição, enfatizar títulos, ações reais e contagens existentes; preservar medidas mínimas e reflow. | Nenhuma opção fictícia ou mudança de fluxo de confirmação. |

Reutilizar testes visuais e de fluxos afetados no Windows; uma execução isolada na candidata, sem build/publicação. Capturas precisam de conferência visual.

## Próximo refinamento — preparação sem publicação (base 1.4.34 d99d919)
Referência e 16 capturas do criador analisadas em 31/12/2026. Reutilizar os componentes atuais, não substituir o framework. Não divulgar dados do computador mostrados nas capturas. Nenhuma versão foi incrementada nesta preparação.

| Item | Causa observada e solução proposta | Limites e aceitação |
|---|---|---|
| Banner | A arte retangular do monitor é um QLabel isolado; pintar luz contínua em todo o cartão e integrar a arte existente por máscara alfa, cache de uma composição por tamanho/DPR/tema. | Textos e navegação nativos; não animar ou aplicar blur global. Comparar bordas, proporção e legibilidade. |
| Telemetria | Valor e detalhes separados do gráfico; mover histórico real para junto do valor, manter cinco cartões proporcionais e contraste branco no escuro. | Sem amostra = N/D; gráfico não preenche lacunas com números inventados. |
| Demais páginas | Atributo visual limitado a seis setores e cartões pequenos demais para títulos ampliados; estender identidade, hierarquia e cartões compactos adaptáveis. | Nenhuma ação nova; manter catálogos/diálogos especializados e navegação em 850/1024/1280 px. |
| Hardware | BIOS isolada, modelo de disco ausente do resumo e dados de ocupação disponíveis em volumes_locais. Agrupar BIOS e placa-mãe, mostrar capacidade real e barra agregada de volumes fixos separada do disco físico. | Não vincular capacidade lógica a disco físico sem mapeamento confirmado; manter relatório completo e campos originais. |
| Rede | Fidelidade reduzida, escala 2500 fixa e diagnóstico sem cartões; escala explícita estável por fase, estados sem medição como travessão, cartões de grandezas existentes. | Motor de rede, consentimento M-Lab, cancelamento, otimização e reversão preservados. Atalho do Início abre Rede sem iniciar consulta. |
| Proteção | Escudo e escopo esticados; pendência reprovada mantém linha, perde seleção e feedback fica no rodapé. Distinguir alias por tag, mostrar motivo e preservar seleção/resultado na própria área. | Não executar nem seguir reparse points; não marcar alias como seguro ou ameaça, não apagar pendências sem hash; manter limites de leitura e registro de alertas. Estado de cada categoria apenas quando há consulta confirmada. |
| Armazenamento | Resumo de volumes visualmente uniforme; ícones e cartão por unidade usando capacidades já lidas. | Não estimar tipo, saúde ou ocupação desconhecida; não acessar discos adicionais. |

Fontes oficiais consultadas: https://doc.qt.io/qt-6/qpainter.html ; https://doc.qt.io/qt-6/qpixmap.html ; https://doc.qt.io/qt-6/highdpi.html ; https://doc.qt.io/qt-6/layout.html ; https://learn.microsoft.com/windows/win32/fileio/reparse-point-tags ; https://learn.microsoft.com/windows/win32/fileio/reparse-point-operations ; https://learn.microsoft.com/powershell/module/storage/get-volume . Reutilização comprovada: painel de hardware, progresso de armazenamento, ícones locais, worker e QSS atuais; nenhuma dependência extra.

Validação preliminar: conferir hashes da base, sintaxe, diff e aplicação sem conflito em cópia isolada. Validação posterior autorizada: Windows, dois temas, 1280×720/1024×650/850×600 + fontes ampliadas, capturas reais de todas as páginas, regressão dirigida de proteção/rede/armazenamento, sem build/publicação até aprovação visual. Não declarar as capturas aprovadas sem renderizar.
