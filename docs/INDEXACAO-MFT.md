# Indexação direta MFT — preparação preventiva
Base experimental 911dac13a95f1a49de850a328591931e43d82cc7. Prioridade: tempo total de construção e reconciliação, não latência de consulta.

## Pesquisa e decisão
FSCTL_ENUM_USN_DATA já existe em ntfs_indice.Volume.enumerate; retorna FRN, pai, nome e atributos, mas não tamanho nem data de modificação do arquivo. TimeStamp USN não equivale a mtime. FSCTL_GET_NTFS_FILE_RECORD retorna registro em uso de ordinal menor ou igual ao solicitado; validar identidade, registros de extensão e custo por chamada. Não adotar leitura bruta de setores como primeira opção.
Fontes:
- https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_enum_usn_data
- https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ns-winioctl-usn_record_v2
- https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_get_ntfs_file_record
- https://learn.microsoft.com/en-us/windows/win32/fileio/walking-a-buffer-of-change-journal-records

## Preparação da implementação
1. Reutilizar Volume.enumerate, records, checkpoint e changes. Criar candidato isolado com mapa FRN de diretórios, reconstrução iterativa com cache, detecção de ciclos e pais ausentes. Manter FRN completo (incluindo sequência).
2. Comparar duas formas de obter metadados: consulta por identificador e enumeração de diretórios em lote. Medir separadamente; a segunda preserva nomes adicionais de hardlinks e permissões de enumeração. Não promover MFT como fonte exclusiva enquanto cobertura não demonstrada.
3. Avaliar FSCTL_GET_NTFS_FILE_RECORD apenas em protótipo de leitura: validar tamanho, identidade retornada, limites de atributos, $ATTRIBUTE_LIST, $FILE_NAME, $STANDARD_INFORMATION e $DATA sem nome; nunca usar tamanho alocado como tamanho lógico. Tratar atributos residentes/não residentes, compressão, sparse, hardlinks e registros de extensão. Não presumir que timestamps duplicados em FILE_NAME estejam atualizados.
4. Respeitar exclusões e reparse points em toda ancestralidade; não contornar ACLs, nem habilitar privilégios extras. Metadados do volume não provam acesso. Verificar cobertura dos diretórios e nomes; fallback integral em ambiguidade. FAT32/exFAT permanecem no motor convencional.
5. Capturar checkpoint antes da leitura; validar identidade do volume, diário e alterações concorrentes antes da promoção. Reutilizar staging, cancelamento e transação de indice_arquivos._montar/_refresh. Não salvar checkpoint que não corresponda à cobertura. Não misturar linhas de tentativa falha.
6. Manter esquema SQLite, FTS, filtros, interface e motor padrão. Instrumentar enumeração, reconstrução, metadados, inserção, FTS e total. Limitar memória e liberar GIL no candidato Rust se perfil justificar.
7. Teste Windows real: comparar conjunto completo de caminhos e metadados com scandir, incluindo hardlinks, Unicode, ACL, junctions, renomeações, arquivos grandes/sparse, cancelamento, unidade removida e diário recriado. Runner anterior não validou MFT nativa; usar volume NTFS real com diário existente. Não criar diário automaticamente.
8. Meta proposta: pelo menos 50% de redução do tempo total em volume representativo, sem perda de cobertura nem regressão material na reconciliação. Meta não é resultado. Comparar cache frio/quente, CPU e RSS. Teste sintético não substitui os aproximadamente 480 mil arquivos do usuário.

## Estado
Pesquisa e desenho preparados; código de indexação MFT completa ainda não implementado. Nenhuma alteração na main, versão ou publicação. Primeiro candidato deve ser medido antes de decidir entre metadados por identificador, leitura de registros ou abordagem híbrida.

## Protótipo de leitura direta
Implementado `mft_read_batch` em Rust: consulta somente leitura por IOCTL, valida ordinal e sequência, fixups, atributos e tamanho lógico; rejeita registros ambíguos ou com extensões. Benchmark Windows consulta apenas IDs de 5.001 caminhos temporários (5.000 IDs), incluindo hardlink, Unicode, dados residentes e não residentes. Enumeração MFT mede o volume real separadamente; nenhuma informação de terceiros é exportada. O benchmark não mede ainda construção SQLite completa, não é motor de produção e não demonstra ganho total. Continua faltando reconstrução com cobertura de ACLs e reconciliação completa. Não habilita diário, não lê setores diretamente, não altera volume, main ou versão.

Primeira execução Windows: extensão compilada; 12 regressões passaram, uma ignorada. A amostra falhou antes da consulta MFT porque `DirEntry.stat()` zera `st_ino` no Windows. Corrigido para `os.stat()` fora da medição de enumeração; seleção de unidade com diário existente. Fonte: https://docs.python.org/3.12/library/os.html#os.DirEntry.stat.

Validação Windows (run 51632490980): 1.392.298 registros no catálogo em 29,151 s; 5.000 chamadas de metadados em Rust em 0,0162 s; scandir da fixture em 0,0229 s; 5.001 caminhos, zero rejeições/divergências. Escopos diferentes, não representam ganho total. O novo candidato `mft_walk_batch` dispensa a enumeração USN e percorre registros descendentes em lotes de 8.192, contando metadados válidos e conferindo exclusivamente IDs da fixture. Continua experimental: diretórios, extensões e casos ambíguos não equivalem a registros completos; não publicar.

### Resultado da leitura descendente (Windows, run 51632902675)
Catálogo Python: 32,895670 s (1.392.293 registros). Leitura direta Rust: 3,489887 s (1.407.920 registros visitados, 1.051.288 arquivos simples interpretados), 89,39% menos tempo nessa etapa experimental (9,43×). 5.001 caminhos de fixture, 0 rejeições e 0 divergências, inclusive na leitura descendente; regressões anteriores 12 passaram e 1 ignorada. Escopos distintos e cache possivelmente aquecido: a comparação mede etapas de leitura, não a indexação completa nem os 480 mil arquivos do usuário. Registros não interpretados incluem diretórios, extensões e casos especiais; não assumir cobertura. Próximo passo: reconstruir caminhos e cobertura de ACL/hardlinks, tratar rejeições com fallback, alimentar staging SQLite e validar reconciliação/tempo total antes de publicar. Main intacta.
