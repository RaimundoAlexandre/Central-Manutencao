# Ampliação do catálogo WinGet — preparação
Base remota verificada: b3779ce34e4c284236e0a8729352299802920eb4.
Sem commit remoto, publicação ou dependências novas.

## Pesquisa preventiva
- Microsoft: https://learn.microsoft.com/windows/package-manager/winget/search
  A consulta vazia permite consultar a fonte completa; --count restringe a
  quantidade (1–1000), portanto não é passado. A integração reutiliza
  sistema.package("search", "", timeout=90), fonte winget e modo não interativo.
- O comando produz uma tabela de texto, não uma API estruturada estável.
  Rejeitar IDs cortados, desalinhados ou inválidos, deduplicar sem alterar IDs,
  informar linhas ignoradas e não afirmar quantidade universal do catálogo.
- Microsoft.WinGet.Client é uma alternativa futura, mas exigiria dependência
  adicional em muitos ambientes. Não instalar módulos, atualizar fontes à
  força, aceitar acordos, executar instalação ou buscar ícones desconhecidos.

## Implementação pronta
- Preservar os 63 aplicativos curados e suas categorias; outros pacotes ficam
  em Outros (WinGet). Paginar em 50; não criar widgets para o catálogo inteiro.
- Primeira abertura não consulta a rede para catálogo completo. Botão
  Catálogo completo lê cache ou consulta em worker existente; atualização
  manual ignora validade; cache atômico de 24h, máximo 32 MiB/100 mil itens.
  Falhas preservam o cache existente. Redução inesperada >20% preserva
  cache e informa possível resposta parcial.
- Busca normalizada local, debounce de 180 ms, seleção persistente entre
  páginas, filtros e atualização; sem instalação automática. Continua a
  revisão e instalação por ID exato existente e pesquisa individual WinGet.
- Sem processo de monitoramento, consulta no startup ou atualização periódica.
- Sem alterações no Seletor compartilhado; somente catálogo integrado.

## Verificações
- Testes Python puros: 20 mil pacotes simulados, parser incluindo Unicode,
  cabeçalho PT, IDs truncados, duplicatas, cache corrompido e indisponibilidade,
  contagem, paginação e pesquisa; passaram. Medição nesta máquina: leitura
  e modelo ~0,23 s, busca ~8 ms (não é benchmark Windows real).
- py_compile e git diff --check passaram.
- Testar_programas.py inclui teste Qt para paginação, seleção, filtro, falha,
  ausência de worker na abertura, limpeza. O workflow atual já o executa.
  PySide6 não disponível neste ambiente: validar no GitHub Actions após
  autorização, sem alegar resultado de teste Qt ainda não executado.
- Antes de publicar: teste real WinGet Windows com fonte disponível, verificar
  contagem, IDs longos e cabeçalho localizado; confirmação de atualização,
  seleção entre páginas, pesquisa sem resultado, timeout, cache e layout
  compacto com tema claro/escuro. O limite de 50 itens independe do total.
- Aplicar patch em base atual após conferir divergências; um commit em lote
  e workflow já existente. Sem alteração de versão nesta etapa preventiva.
