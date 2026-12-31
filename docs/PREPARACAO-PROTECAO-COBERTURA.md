# Proteção — cobertura e verificação individual
Base: 16524423379c75985efb7162db860558f6182993 (1.4.30). Preparado localmente, sem alteração remota.

## Causa e pesquisa preventiva
- O print comprova análise parcial com 11 candidatos consultados; não identifica qual limite ou erro ocorreu.
- _auditar_hashes agrupava tamanho excedido, orçamento, falha de leitura e mudança de arquivo em um booleano; _regular não informava a razão de indisponibilidade. Contagem anterior era de tentativas, não necessariamente hashes concluídos.
- Documentação Python 3.12, stat/fstat e links: https://docs.python.org/3.12/library/os.html ; leitura incremental de hashes: https://docs.python.org/3.12/library/hashlib.html
- Erros Win32: https://learn.microsoft.com/pt-br/windows/win32/debug/system-error-codes--0-499- (2/3 ausente; 5 acesso negado; 32/33 compartilhamento/bloqueio). Não inferir malware de falha de acesso.
- Verificação de hash local compara apenas indicadores conhecidos; o Defender é um mecanismo diferente. Não substituir sua verificação nem contornar exclusões: https://learn.microsoft.com/powershell/module/defender/start-mpscan

## Patch preparado
- Preservar orçamento automático: 160 tentativas, 128 MiB cumulativos, 32 MiB/arquivo, ordenação de candidatos e monitor de 60 s. Reutilizar o stat inicial, limitar blocos a 1 MiB e ao tamanho observado, comparar metadados do descritor e do caminho; não abrir candidatos após o orçamento esgotado. Nenhuma nova varredura, PowerShell, upload, assinatura ou consulta de diretório no monitor.
- Identificar motivo e caminho de cada candidato não verificado: ausente, bloqueado, acesso negado, caminho não permitido/link, tipo não regular, alteração, falha de leitura, limite de tamanho, quantidade ou orçamento total. Tamanho quando conhecido. Registrar até 256 pendências e contar as demais; não confundir escopo limitado com varredura integral ou declarar segurança.
- Botão de rodapé Pendências (N), só quando necessário; página inline com caminho, motivo, tamanho, detalhes das fontes incompletas e ação Verificar selecionado. Renderizar a tabela somente quando aberta. Não inserir pendências nos riscos nem modificar contadores de alertas.
- Uma verificação explícita por vez, no worker existente, teto individual de 256 MiB. Sem nova enumeração, sem execução, sem corrigir ou ignorar automaticamente. Arquivos acima de 256 MiB conservam pendência; arquivos maiores que 32 MiB com IOC confirmado não ganham opção de exclusão automática, pois a correção existente usa o limite normal.
- Remover pendência só se o hash for concluído, registrar eventual IOC confirmado no painel de alertas, conservar demais alertas e erros de outras consultas. Sem persistência da lista, sem cache de aprovação, sem lista branca.
- O resultado mantém a interface tupla dos consumidores anteriores; os dados de cobertura são metadados adicionais. A análise permanece limitada às fontes existentes e aos candidatos enumerados, não é varredura completa de disco. Prazo real depende do armazenamento; não há garantia de tempo máximo de uma operação de leitura bloqueante do SO.

## Testes
- Python: testes de precisão originais e novos aprovados, incluindo limites de leitura e quantidade, deduplicação, motivos, candidatos omitidos, arquivo local inofensivo, SHA-256, verificação individual sem inventário, detecção IOC e bloqueio de correção acima de 32 MiB.
- py_compile e git diff --check aprovados. Preparados testes de interface para exibição, seleção, ação individual e contagem, sem PySide6 disponível neste ambiente.
- Após autorização, aplicar patch em um commit junto à versão/notas; executar fluxo existente no GitHub Actions e publicar só se aprovado. Validar no Windows real o motivo dos candidatos antes não verificados e se a interface permanece responsiva.
