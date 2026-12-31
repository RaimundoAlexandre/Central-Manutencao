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
