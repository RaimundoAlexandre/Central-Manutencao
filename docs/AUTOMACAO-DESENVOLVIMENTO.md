# Automação segura e econômica — WinOptimus
Base funcional: 1.4.15. Planejamento 1.4.16: padronização visual global. Este documento não altera código, versão ou publicação.

## Fluxo
1. Consultar este documento, MODERNIZACAO.md, VISUAL-INICIO.md e VISUAL-PROGRAMAS.md antes de pesquisar novamente. Registrar novas lacunas, fontes, causas, prevenção, correção e validação.
2. Fixar SHA atual, inventariar páginas, diálogos, componentes e testes; mapear dependências e preservar callbacks, assinaturas e ações administrativas.
3. Preparar alterações em lote fora da main, preferencialmente no modo Instantâneo quando disponível. Usar tema.py, componentes.py e visual.py como pontos de reutilização; preservar Início e Programas aprovados. Não aplicar mudanças funcionais sem autorização.
4. Automatizar apenas transformações determinísticas com pré-condições, contagem esperada de ocorrências, modo de simulação, lista explícita de arquivos e idempotência. AST para localizar estruturas Python; evitar reformatar arquivos inteiros ou substituir texto indiscriminadamente.
5. Validar diff, git apply --check, git diff --check e compileall; conferir que nenhuma funcionalidade, tradução, conexão de sinal ou dependência foi removida. Se SHA mudou, revalidar somente divergências. Não aplicar parcialmente nem usar force push.
6. Agrupar alterações aprovadas em commit atômico; atualizar versão somente quando pronto para publicação. O workflow publicar.yml dispara em main quando versao.py muda. Usar testes direcionados e regressões existentes antes de uma única compilação; se falhar, corrigir causa e reaproveitar artefatos aprovados quando o fluxo permitir. Não desativar auditoria ou testes de segurança para economizar.
7. Confirmar release e atualização incremental; registrar resultado real, não presumir sucesso. Solicitar autorização para gasto extraordinário ou alteração fora do escopo. Não garantir consumo zero de créditos.

## Matriz preventiva
| Risco/causa | Prevenção | Correção e validação |
|---|---|---|
| Base divergente | SHA fixo e verificação antes do envio | Rebase/regerar somente arquivos conflitantes; conferir diff |
| Patch parcial ou duplicado | git apply --check, pré-condições, idempotência | Abortar sem modificar main; segunda execução sem diferenças |
| Substituição indevida | AST e alvos explícitos | Restaurar trecho, conferir assinaturas e callbacks |
| Sintaxe/importações quebradas | compileall e testes de importação no ambiente apropriado | Corrigir antes do commit |
| QSS global vaza para outras telas | Seletores específicos e propriedades semânticas | Restringir seletores; validar ambos os temas |
| Rolagem dupla, cortes e sobreposição | Layouts adaptáveis, QSizePolicy, rolagem interna única | Remover contêiner externo desnecessário; testar roda nos limites e tamanhos 1280x720 e 850x545/600, DPI distintos |
| Interface lenta | Cache de ícones e imagens, QPainter leve, sem efeitos contínuos desnecessários; workers existentes | Medir antes/depois, eliminar repinturas e bloqueios da thread GUI |
| Listas grandes | Preservar busca e paginação existentes; avaliar model/view apenas se necessário | Testar volume representativo e tempo de resposta |
| Descrições ambíguas | Revisar título, descrição e tooltip em ambos os idiomas suportados | Conferir finalidade real; YouTube: Baixar vídeos e músicas do YouTube, aviso de uso autorizado |
| Redundância visual | Mapear ações e destinos antes de reorganizar | Preservar acesso a cada ação; não duplicar implementação |
| Compilações repetidas | Um lote aprovado, versão alterada no commit final | Corrigir falha específica; usar recuperação de publicação existente quando aplicável |
| Cache incompatível | Se necessário, chave por SO, Python e hash de dependências | Invalidar cache; não reutilizar ambiente binário incompatível |

## Escopo visual
Todas as páginas, subseções, ferramentas internas (inclusive Buscar arquivos e downloads YouTube), diálogos de confirmação/progresso/resultados, tabelas, filtros e seletores. Preservar funcionalidades, segurança, desempenho, temas claro/escuro e atualização incremental. Prévias e reorganizações sujeitas à aprovação. Não adicionar dependências sem necessidade demonstrada.

## Referências técnicas para consulta
- https://git-scm.com/docs/git-apply
- https://git-scm.com/docs/git-diff
- https://docs.python.org/3/library/ast.html
- https://docs.python.org/3/library/compileall.html
- https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QSizePolicy.html
- https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QScrollArea.html
- https://doc.qt.io/qt-6/stylesheet-syntax.html
- https://doc.qt.io/qt-6/model-view-programming.html
- https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions
- https://docs.github.com/en/actions/using-workflows/caching-dependencies-to-speed-up-workflows

## Implementação 1.4.16
- Base fixada: cfc5afe382f66e0ed88cc02711e829a798a5c8b0.
- Estilo: propriedade visualModerno, degradês leves e componentes Qt compartilhados. Início, menu e Programas conservam os seletores existentes.
- Geometria: página raiz fixa; conteúdo rolável de forma independente, abas e filtros fora da região de rolagem quando aplicável. Não ocultar rolagem horizontal para simular ajuste.
- Armazenamento: enumera volumes locais acessíveis, em worker existente, no primeiro acesso ou atualização explícita. Não consulta rede nem altera dados; capacidade indisponível não é estimada.
- Reversão: remove atalhos duplicados preservando as ações nas suas páginas originais. Nenhum comando ou desinstalador modificado.
- YT: somente alterações de apresentação e nome; mantém restrição de downloads autorizados e a conversão local existente.
- Validação prevista no fluxo de publicação: regressões, capturas Qt dos setores e utilitários, temas claro/escuro, dimensões compactas e fonte ampliada. A economia de créditos não foi medida.
