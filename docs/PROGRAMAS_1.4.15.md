# Programas — correção de rolagem externa (1.4.15)
- Causa confirmada: navegacao.py cria QScrollArea para Programas e apenas oculta as barras; a roda/gestos ainda podem deslocar o conteúdo.
- Referência preventiva: https://doc.qt.io/qt-6/qscrollarea.html e https://doc.qt.io/qt-6/qabstractscrollarea.html; políticas de barras definem visibilidade, não removem o contêiner rolável.
- Solução: inserir a página QWidget diretamente no QStackedWidget, com área de abas flexível e altura da tabela adaptável. As listas internas continuam roláveis. Não alterar outros setores, ordem, ações ou motores administrativos.
- Aceitação: página sem ancestral QScrollArea, tabela populada com dezenas de registros, roda dentro da lista e fora, inclusive no limite inferior; confirmar cabeçalho, indicadores, filtros e rodapé fixos e visíveis em tamanhos normal e compacto. Capturas Qt reais nos dois temas; validação Windows no único fluxo de publicação incremental.
