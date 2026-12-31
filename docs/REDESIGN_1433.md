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
