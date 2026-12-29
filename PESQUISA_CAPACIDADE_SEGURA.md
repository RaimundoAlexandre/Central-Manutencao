# WinOptimus — pesquisa preventiva: proteção MBR e VHD de laboratório

Base revisada: main, versão 1.4.18, bcae9a60e2bf93631ce303785520104cbc17aeb4.
Preparação e implementação autorizada em 29/12/2026. Versão candidata 1.4.19.

## Evidência e causas

* USB de teste do Alexandre: Generic Flash Disk, MBR, 15.728.640.000 bytes, 512 B por setor; E: formatado em NTFS.
* Get-Partition: IsBoot=false, IsSystem=false, IsOffline=false, IsHidden=null, IsReadOnly=null, OperationalStatus=Online.
* capacidade_disco.motivo() bloqueava a partição porque cada flag tinha de ser exatamente False. Valores null não são prova de proteção nem autorização.
* Imagem expansível E:\WinOptimusTeste.vhdx montada em D: (32 GiB; espaço físico do USB 14,6 GiB). Outra regra permite somente USB, SD e MMC; o bloqueio inicial do VHD é intencional.

## Mudanças preparadas

1. consultas_windows.mapa_discos extrai OperationalStatus; consulta GetVolumeInformationW pelo GUID quando dois atributos são desconhecidos em MBR comum.
2. capacidade_disco mantém todas as regras críticas; fallback limitado a MBR de dados 0x07, 0x0B, 0x0C, Online, flags críticas explicitamente falsas e volume GUID com flag FILE_READ_ONLY_VOLUME ausente mediante consulta bem-sucedida. Não altera valores originais e não converte null globalmente em false.
3. VHD de laboratório é opt-in por processo: WINOPTIMUS_TEST_VHD=E:\WinOptimusTeste.vhdx. Somente imagem com nome fixo diretamente na raiz de USB NTFS elegível, confirmada por Get-DiskImage e Get-Disk e associada a número, Path, UniqueId e identidade do anfitrião. Sem prova, nada muda. Nenhum disco interno ou VHD comum é liberado.
4. Preflight e revalidação antes de gravar conferem GUID do alvo e do USB, ausência de pagefile nos dois, alvo vazio e USB contendo somente a própria imagem não-reparse e metadados permitidos. Nenhuma escrita em disco bruto. UI identifica laboratório, alerta espaço físico e mostra bytes gravados separados dos verificados; falha de gravação não prova falsificação ou capacidade íntegra.
5. Fluxo de publicação inclui regressão direcionada (sem escrita em dispositivos). Publicação autorizada da versão 1.4.19 condicionada ao sucesso do fluxo.

## Fontes oficiais

* MSFT_Partition: https://learn.microsoft.com/windows-hardware/drivers/storage/msft-partition
* MSFT_Disk: https://learn.microsoft.com/windows-hardware/drivers/storage/msft-disk
* GetVolumeInformationW (FILE_READ_ONLY_VOLUME): https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-getvolumeinformationw
* Tipos MBR: https://learn.microsoft.com/windows/win32/fileio/disk-partition-types
* Get-DiskImage, associação a Get-Disk: https://learn.microsoft.com/powershell/module/storage/get-diskimage
* VHD expansível pode falhar por espaço do anfitrião: https://learn.microsoft.com/windows/win32/api/virtdisk/nf-virtdisk-expandvirtualdisk

## Validação

Local: executar testar_capacidade_segura.py; no Linux, sistema.py substituído por stub e APIs Windows simuladas. Sintaxe Python por py_compile; 21 testes locais aprovados com simulação. O teste adicional de consulta nativa somente-leitura roda no CI Windows; sem hardware USB real neste ambiente.

Na implementação: conferir HEAD e aplicar patch em lote; executar a regressão no Windows real (ambiente já previsto pelo CI), sem iniciar build remoto extra. Para o teste orgânico, fechar a instância existente do WinOptimus, iniciar a nova versão pelo PowerShell com `$env:WINOPTIMUS_TEST_VHD='E:\WinOptimusTeste.vhdx'` e confirmar que D: é VHD de laboratório; E: fica elegível mas o preflight bloqueia enquanto contiver a imagem. C: e outros internos permanecem bloqueados. Não desconectar o USB durante o teste. A imagem pode consumir todo seu espaço e ficar inconsistente; remover/desmontar após o experimento. O resultado esperado é erro de gravação abaixo de 32 GiB, não uma medida garantida de capacidade nem autenticação de marca; em falta de espaço antes da fase de releitura, os bytes gravados não são considerados íntegros. Reabrir sem a variável (ou removê-la) e conferir VHD bloqueado. Para testar o USB normal, desmontar e excluir somente a imagem descartável com autorização. Sem confirmação da prova, manter botão desabilitado.
