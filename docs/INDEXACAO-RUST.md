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
- `.github/workflows/experimento-rust.yml`: validação e artefato sem release, acionada apenas por mudanças do experimento na branch isolada. Mede criação e reconciliação, CPU e RSS amostrada.
- Antes de empacotar: congelar Cargo.lock e versão Maturin verificadas, auditar crates, confirmar wheel/arquivos .pyd no PyInstaller e manifesto incremental. Não alterar o pipeline de publicação estável nesta etapa.

A captura do usuário mostra índice prévio com 480.656 arquivos e consulta de 0,003 s, enquanto uma nova varredura está ativa. Isso é compatível com reconciliação periódica; a captura não comprova a causa exata. O lote informa o motivo do fallback USN sem modificar frequência nem apagar o cache.

## Resultado Windows (24/12/2026)
Execução: https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51627903832
Commit testado: 8cd499d7c5f314bfee0e829ba2df871fc21bfba6. Wheel CPython 3.12 x64 gerado e importado. 13 testes: 12 aprovados, 1 pulado (MFT/USN nativo do volume não habilitado no runner). 20.000 arquivos sintéticos, três repetições por motor, equivalência de todos os registros.

| Métrica (mediana) | Python | Rust |
|---|---:|---:|
| Criação total (s) | 0,566551 | 0,542985 |
| Criação: varredura + inserções (s) | 0,346880 | 0,324358 |
| Reconciliação total (s) | 0,777938 | 0,674397 |
| Reconciliação: varredura + inserções (s) | 0,226557 | 0,167444 |
| CPU criação (s) | 0,281250 | 0,234375 |
| CPU reconciliação (s) | 0,281250 | 0,250000 |
| Pico de RSS criação (MiB) | 41,855469 | 42,394531 |
| Pico de RSS reconciliação (MiB) | 44,390625 | 46,234375 |

Redução total aproximada de 4,2% na criação e 13,3% na reconciliação; resultados não extrapoláveis a unidades reais. As etapas restantes da reconciliação (incluindo comparação e atualização SQLite) consumiram aproximadamente 0,507 s mesmo com Rust. Não promover automaticamente à main: otimizar o trabalho evitável da reconciliação e avaliar indexação NTFS direta com garantias de equivalência antes de distribuir um binário adicional. A versão 1.4.16 continua inalterada.

## Segunda candidata: enumeração Win32 com buffer grande
Após o primeiro benchmark, a prioridade permanece a indexação completa. A biblioteca padrão Rust já usa FindFirstFileExW no Windows, mas de forma conservadora (sem LARGE_FETCH). A segunda candidata utiliza a opção FIND_FIRST_EX_LARGE_FETCH e WIN32_FIND_DATAW diretamente; o buffer maior pode reduzir chamadas ao sistema. Sem acesso ao conteúdo, sem driver, sem MFT bruta. Mantém leitura somente de metadados, RAII para handles, exclusão de reparse points, prefixo de caminhos longos, fallback sem flag se o driver a rejeitar. Nova dependência windows-sys fixada em 0.59.0. Não alterar a busca/FTS ou as regras conservadoras do USN. Testar equivalência e comparar com Python usando 50 mil arquivos antes de qualquer distribuição.

Fontes: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-findfirstfileexw ; https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ns-minwinbase-win32_find_dataw ; https://doc.rust-lang.org/stable/std/fs/fn.read_dir.html ; https://rust.googlesource.com/rust/+/43ba58a79a834440c9604ce423e43085f60f2217/library/std/src/sys/fs/windows.rs

## Resultado da segunda candidata (50 mil arquivos)
Execução Windows: https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51628834859. Commit 5198976fa5bba604843c23397219828cb7831050. Wheel gerado, 12 testes aprovados e um teste nativo de volume pulado.

| Métrica (mediana de três) | Python | Rust Win32 |
|---|---:|---:|
| Criação total (s) | 1,692261 | 1,506179 |
| Criação: varredura + inserção (s) | 1,215189 | 1,119957 |
| Reconciliação total (s) | 1,927411 | 2,864753 |
| Reconciliação: varredura + inserção (s) | 0,512287 | 0,400483 |
| CPU criação (s) | 0,718750 | 0,578125 |
| CPU reconciliação (s) | 0,703125 | 0,593750 |

Redução na construção inicial de 11,0%; reconciliação total 48,6% mais lenta neste lote apesar de etapa de varredura/inserção mais curta. Sem ganho consistente ponta a ponta. Não publicar a versão estável com essa alteração. A próxima alternativa deve mudar o algoritmo de indexação: investigar MFT com metadados completos e cobertura equivalente, ou reduzir reconciliações completas sem relaxar as condições de segurança. Não extrapolar dados sintéticos à unidade real do usuário.


## Decisão de publicação 1.4.17
A enumeração em lotes sem catálogo MFT será o padrão automático em NTFS, com fallback Python e atualização localizada USN. MFT híbrida continua opt-in experimental; medições sintéticas anteriores não são garantia de desempenho no computador do usuário.
