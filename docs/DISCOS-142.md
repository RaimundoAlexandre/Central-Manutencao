# WinOptimus 1.4.2 — armazenamento
- Saúde: cartões compactos (estado, temperatura, desgaste, capacidade), detalhes e exportação sob demanda; Windows nativo e SMART externo opcional com autorização, associado somente por serial único; sem serial no relatório.
- Autenticidade e capacidade: somente mídia USB/SD/MMC elegível de volume único vazio (exceto pasta do sistema), com backup e autorização. Identidade física, partição, volume GUID e montagem revalidados antes da gravação. Arquivos exclusivos novos, sem cache do Windows, escrita síncrona e remoção por handle. Grava todos os blocos de 4 MiB distintos antes de reler e comparar SHA-256; cancela entre blocos. Reserva 64 MiB livres; cobertura informada apenas dos bytes efetivamente verificados, não mede capacidade de partições ocupadas ou não alocadas e não certifica a marca. Mídia falsificada pode corromper o próprio sistema de arquivos mesmo vazia; não testamos mídias com dados.
- Gerenciador: uma consulta para discos e partições; barras finas e selecionáveis, chips, ocupação real e maior extensão livre, detalhes/CSV sob demanda. Intervalos gráficos podem conter metadados; somente LargestFreeExtent reportado pelo Windows permite criação, sem inicialização de disco.
- Operações físicas explicitamente autorizadas pelo usuário: criar, formatar, excluir e redimensionar somente discos de dados GPT elegíveis e volumes NTFS identificados; alterar nome/letra preservado. Bloqueio de discos de sistema, partições EFI/recuperação, pagefile, volumes ocultos/sem letra, offline e somente leitura; identidades e limites reconsultados no executor, seleção explícita e confirmação de perda de dados. Operações validadas em VHD descartável, não em disco físico do usuário.
- Sem mudanças de protocolo, launcher, dependências ou identidade visual das demais telas.
## Validação
- [Execução Windows 51370783536](https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51370783536) aprovada: capturas Qt em ambos os temas, seleção, proteção, mídia falsa simulada e cancelamento; VHD descartável real criado, rótulo/letra alterados, E/S direta, redimensionado, formatado e excluído. Nenhuma mutação em disco físico.
## Referências
- https://learn.microsoft.com/windows/win32/fileio/file-buffering
- https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-getvolumenameforvolumemountpointw
- https://learn.microsoft.com/powershell/module/storage/new-partition
- https://learn.microsoft.com/powershell/module/storage/format-volume
- https://learn.microsoft.com/powershell/module/storage/get-volume
- https://learn.microsoft.com/powershell/module/storage/get-storagereliabilitycounter
