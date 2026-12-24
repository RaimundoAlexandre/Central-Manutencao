# Programas — acabamento e integração (1.4.13)

- Referência aprovada: Painel de Programas WinOptimus; quatro cartões, abas, lista e ações por linha. O painel anterior abria três diálogos a partir de cartões.
- Base técnica já registrada em docs/MODERNIZACAO.md, etapa 05, e docs/VISUAL-INICIO.md: Qt QSS, QTabWidget, QTableWidget, WinGet list/upgrade, catálogo e inventário independente. Reutiliza a solução atual em vez de adicionar bibliotecas.
- Lista do Registro e consultas WinGet são independentes. Vínculo somente quando nome e versão exatos são únicos em ambas as fontes; a remoção e a instalação seguem a revisão e a revalidação existentes. Caso ambíguo, use a aba Desinstalação ou o Windows.
- Tamanho estimado pelo Registro, parcial quando faltam valores; resíduos identificados somente depois da análise explícita, sem exclusão automática. Não confundir estimativa com ocupação medida.
- Abas de catálogo e nativos usam os componentes existentes; consultas em segundo plano, bloqueio de fechamento durante atividade, tema claro/escuro. O menu, as demais páginas e a atualização incremental permanecem inalterados.
- Aceitação: captura dos widgets reais Windows em ambos os temas, 1280×720 e 850×600, ações sem ambiguidades, cancelamento de confirmação; regressões e migração no fluxo oficial único.
