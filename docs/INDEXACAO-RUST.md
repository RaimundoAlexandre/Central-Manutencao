# Experimento Rust — indexação de arquivos, base 1.4.16

## Pesquisa preventiva
A pesquisa é rápida; o gargalo observado é a varredura de metadados e, possivelmente, a gravação/reconstrução FTS. A versão atual já possui MFT para prévia quando não há índice e USN para atualização incremental. A criação completa e reconciliação usam os.scandir, lotes de 4096 e uma promoção transacional. Não há medição de aceleração real em Rust.

| Item | Risco / causa | Solução candidata e validação |
|---|---|---|
| Ponte Python/Rust | GIL e cópias linha a linha | PyO3 0.23.5 + Maturin, extensão nativa em lotes limitados, liberar GIL na leitura; teste de importação e equivalência. |
| Varredura | I/O, metadados, junctions, caminhos extensos | std::fs::read_dir e DirEntry::metadata sem seguir links; excluir reparse points. Comparar com Python; não prometer ganho. Considerar FindFirstFileExW/LARGE_FETCH após perfil. |
| Unicode e metadados | Casefold, extensões, datas e nomes NTFS | Preservar normalização Python e formato SQLite, conversão temporal em Rust, abortar nomes não representáveis sem substituição silenciosa. |
| Cancelamento/consistência | Unidade removida, arquivos inacessíveis, falha nativa | Cancelamento entre lotes; respeitar validação da unidade e staging atual; fallback reinicia a transação, jamais mistura índices parciais. |
| USN/MFT | Diário indisponível, recriado, limite de 20 mil alterações, mudanças estruturais, hardlinks/permissões | Manter mecanismos e fallback atuais; medir causa concreta. Rust não elimina a necessidade de reconciliação. O índice atual tenta USN após 60 s, reconciliação automática após 900 s quando necessário. Não aumentar intervalos nem relaxar proteção. |
| SQLite/FTS5 | Inserções, rebuild, WAL e estímulo ao disco | Um escritor e esquema atual; medir tempo de varredura+inserções e tempo total separadamente; otimizar SQLite somente se comprovado. |
| Distribuição | Binário incompatível/ausente | Wheel CPython 3.12 x64 MSVC, compilação no Windows, dependências fixadas antes de publicar; não exigir Rust instalado do usuário. Pipeline manual separado, sem versão/release. |
| Paralelismo | SSD, HDD, USB e RAM têm características diferentes | Candidato inicialmente sequencial; testar número limitado de workers só depois de medir gargalo. |

## Referências primárias
- https://docs.rs/pyo3/0.23.5/pyo3/marker/struct.Python.html#method.allow_threads
- https://www.maturin.rs/tutorial.html
- https://www.maturin.rs/distribution.html
- https://doc.rust-lang.org/std/fs/struct.DirEntry.html#method.metadata
- https://learn.microsoft.com/pt-br/windows/win32/api/winioctl/ni-winioctl-fsctl_enum_usn_data
- https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ns-winioctl-usn_record_v2
- https://learn.microsoft.com/en-us/windows/win32/fileio/walking-a-buffer-of-change-journal-records
- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-findfirstfileexw
- https://www.sqlite.org/fts5.html

## Critério de adoção
Motor Python continua padrão. Motor Rust estrito apenas para medição, auto retorna ao Python se a extensão faltar ou a varredura nativa falhar. Nunca faz downloads ou lê conteúdo dos arquivos. MFT/USN, SQLite, filtros, identidade da unidade, prévia e interface continuam existentes. Se não houver ganho material e equivalência de resultados, não publicar o motor nativo. Validar em Windows 10/11, NTFS e unidades FAT32/exFAT realmente disponíveis, com HDD/SSD/USB, identificando casos não testados. Repetir medições alternando ordem e distinguir cache quente/frio.

Etapa seguinte, condicionada a resultados: avaliar leitura rápida da MFT para índice completo, incluindo tamanho, modificação, múltiplos nomes, permissões e diretórios renomeados. Não usar a prévia MFT como índice completo nem trocar leitura conservadora por acesso bruto.

## Lote preparado
- `rust_index/`: extensão PyO3; `indice_rust.py`: adaptador de lotes.
- `indice_arquivos.montar(..., engine="rust")`: modo estrito para testes; `engine="auto"`: fallback; padrão Python. Também aceita WINOPTIMUS_INDEX_ENGINE na execução experimental.
- `testar_indice_rust.py`: equivalência, filtros, exclusões, junctions, cancelamento, fallback, identidade e diagnóstico USN.
- `benchmark_indice_rust.py --arquivos 5000 --repeticoes 3`: comparação alternada, tempo total e varredura+inserção, conferência de registros; não confundir com benchmark em unidades reais.
- `.github/workflows/experimento-rust.yml`: validação manual e artefato, sem release. O workflow precisa existir na branch padrão para ficar disponível via workflow_dispatch; pode ser executado manualmente em ambiente Windows antes disso seguindo os comandos do YAML.
- Antes de empacotar: congelar Cargo.lock e versão Maturin verificadas, auditar crates, confirmar wheel/arquivos .pyd no PyInstaller e manifesto incremental. Não alterar o pipeline de publicação estável nesta etapa.

A captura do usuário mostra índice prévio com 480.656 arquivos e consulta de 0,003 s, enquanto uma nova varredura está ativa. Isso é compatível com reconciliação periódica; a captura não comprova a causa exata. O lote informa o motivo do fallback USN sem modificar frequência nem apagar o cache.
