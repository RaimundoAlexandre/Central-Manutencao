# WinOptimus 1.4.1 — correções dos testes manuais
Base: release 1.4.0. Preserva protocolo 1 e atualização compatível desde 1.3.13.
- Inicialização: entradas Run por conta e computador (vistas 32/64), cópia original por escopo e reversão. Não altera StartupApproved nem serviços/tarefas; estados controlados pelo Windows continuam no atalho oficial. Proteções de entradas essenciais conhecidas e confirmação dos efeitos em todos os usuários.
- Painel: reserva duas linhas nas ações rápidas; rodapé lateral limpo (tema/idioma em Configurações; hardware em Sistema); GPU por NVML ou contadores WDDM, zero somente informado pelo driver.
- Saúde: inventário CIM físico por propriedades não convertidas, fallback Win32, consulta separada de confiabilidade com tempo limitado e associação por ObjectId. Ausência de contadores não apaga discos identificados. SMART externo continua opcional e autorizado.
- Hardware: cartão único, detalhes de computador e atalho nativo preservados; favoritos antigos resolvem para Hardware.
- Dispositivos: árvore por classe, filtro e dados reais de drivers associados por ID, reconsulta explícita via PnPUtil. Consulta de drivers nas configurações oficiais; sem instalar automaticamente.
- Som: MMDevice/Core Audio, entrada/saída, estados, padrão multimídia, volume/mudo com revisão, pico sob demanda sem capturar/guardar áudio. Alterar dispositivo padrão e testes de reprodução ficam nas configurações oficiais, sem interfaces COM não documentadas. Controladores/driver mantidos em detalhes.
- Discos: espaço ocupado/livre nos volumes quando consultável, maior extensão livre, rótulo/letra de volumes GPT NTFS elegíveis, criação/formatação/exclusão/redimensionamento exclusivamente VHD de teste; validação de identidade e proteção de discos/partições críticos. Não inicializa nem limpa discos inteiros.
- Otimização: conclusão na janela, detalhes no histórico, sem popup redundante.
- Testes locais com widgets e dados simulados e consultas Windows nativas somente leitura. A VM não comprova sensores NVIDIA, hardware de áudio nem efeitos administrativos no computador do usuário.
## Validação
- Testes focados no Windows aprovados: [execução 51361302348](https://github.com/RaimundoAlexandre/Central-Manutencao/actions/runs/51361302348), incluindo inventário de discos, PnP e chamada de enumeração Core Audio. Nenhuma alteração administrativa executada.
- Um teste inicial de CI parou na detecção de branch nova; a condição foi corrigida e a execução seguinte aprovada.
## Referências
- https://learn.microsoft.com/windows/win32/setupapi/run-and-runonce-registry-keys
- https://docs.nvidia.com/deploy/nvml-api/latest/nvml-api-reference.html
- https://learn.microsoft.com/powershell/module/storage/get-storagereliabilitycounter
- https://learn.microsoft.com/windows/win32/api/mmdeviceapi/nf-mmdeviceapi-immdeviceenumerator-enumaudioendpoints
- https://learn.microsoft.com/windows/win32/api/endpointvolume/nn-endpointvolume-iaudioendpointvolume
- https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax
- https://learn.microsoft.com/powershell/module/storage/new-partition
