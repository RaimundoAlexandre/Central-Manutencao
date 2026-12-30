# Revisão preventiva — proposta 1.4.25

Base verificada: `03b1288aa2094d94be21da0f1a541b34bae637f3` (1.4.24).
Objetivo: corrigir em lote, sem tocar no motor FlashTester, no mapa homologado,
no leiaute aprovado nem no protocolo de atualização. Nenhuma publicação nesta
fase. A versão seguinte será ativada somente mediante autorização.

## 1. Recuperação em partições MBR
- Causa: `recuperacao_motor.volumes` descartava atributos nulos, mesmo quando o
  volume tinha letra, GUID, formato e identidade válidos. Foi reproduzido no
  código com a resposta observada no pendrive (IsHidden/IsReadOnly nulos).
- Fontes: [MSFT_Partition](https://learn.microsoft.com/windows-hardware/drivers/storage/msft-partition),
  [GetVolumeInformationW](https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-getvolumeinformationw).
  O código de capacidade já homologado contém `mbr_comum` e prova independente
  do volume; o motor existente The Sleuth Kit continua intacto.
- Solução: reutilizar a prova MBR de dados online, GUID válido e evidência
  explícita de leitura. A opção de consulta adicional é exclusiva da recuperação.
  Origem continua somente leitura, inclusive se não gravável; destino continua
  fora do disco físico de origem e comprovadamente gravável. Nenhum atributo
  nulo GPT, mídia desconhecida, partição oculta/offline ou ID ausente é liberado.
- Limite: não reconstitui metadados já sobrescritos ou eliminados por TRIM;
  não autoriza VHD de produção nem altera a política de teste de capacidade.
- Aceitação: cenários negativos e MBR sintético, testes anteriores de capacidade
  sem alteração de comportamento, recuperação de bytes e SHA-256 em VHDs
  descartáveis FAT32/exFAT MBR, NTFS GPT e destino MBR.

## 2. Backup da limpeza do Registro
- Causa: `registro.corrigir` revalidava a referência, mas removia sem backup.
  O fluxo de desinstalação profunda já tem backup de chaves; não estender a
  exclusão nem exportar todos os valores de Run quando apenas um é removido.
- Fontes: [reg save](https://learn.microsoft.com/windows-server/administration/windows-commands/reg-save),
  [reg import](https://learn.microsoft.com/windows-server/administration/windows-commands/reg-import),
  [visões WOW64](https://learn.microsoft.com/windows/win32/winprog64/accessing-an-alternate-registry-view),
  [Wine: formato de Registro](https://github.com/wine-mirror/wine/blob/master/server/registry.c).
- Solução: snapshot tipado antes da ação, backup .reg UTF-16LE exclusivo e
  sincronizado em Dados/backup-registro, nome reg32/reg64; conferir conteúdo e
  alvo mais uma vez. Tipo não representável, mudança, falta de acesso ou falha
  de gravação impede excluir aquele item. Não alterar critérios conservadores
  anteriores. Retirar texto obsoleto "Sem backup" (uma confirmação mantida).
- Limites: .reg armazena valores, não ACL/descritor de segurança nem todo o hive.
  Restaurar manualmente após revisão, na conta e visão corretas:
  `reg import "arquivo-reg32.reg" /reg:32` ou `/reg:64`. Não importar
  automaticamente arquivos externos, nem sobrescrever configurações posteriores.
  Revalidação reduz corridas, não constitui transação do Registro.
- Aceitação: prova de backup antes de DeleteValue, disco cheio, valor alterado,
  preservação da visão, tipos comuns e round trip nativo restrito a uma chave
  HKCU de teste com UUID. Nenhuma chave real de aplicativos nas provas.

## 3. Ferramentas externas sem privilégio desnecessário
- Causa: o processo principal é administrativo (__uac-admin), de modo que
  FFmpeg/FFprobe/yt-dlp/Deno herdavam privilégios sem necessidade.
- Fontes: [Microsoft SAFER](https://learn.microsoft.com/windows/win32/api/winsafer/nf-winsafer-safercomputetokenfromlevel),
  [CreateProcessAsUser](https://learn.microsoft.com/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessasuserw),
  [herança limitada de handles](https://learn.microsoft.com/windows/win32/procthread/creating-processes),
  [gsudo TokenProvider](https://github.com/gerardog/gsudo/blob/master/src/gsudo/Tokens/TokenProvider.cs),
  [gsudo ProcessFactory](https://github.com/gerardog/gsudo/blob/master/src/gsudo/Helpers/ProcessFactory.cs),
  [CreateRestrictedToken](https://learn.microsoft.com/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken),
  [TOKEN_INFORMATION_CLASS](https://learn.microsoft.com/windows/win32/api/winnt/ne-winnt-token_information_class),
  [UAC desativado](https://devblogs.microsoft.com/oldnewthing/20150618-00/?p=45351).
- Solução: token primário restrito do próprio chamador pela API CreateRestrictedToken,
  sem serviço nem dependência externa. O SAFER seguido de filtro passou a verificação
  de direitos mas retornou 1314 na criação do processo em Windows Server; o método
  documentado de filtrar diretamente o token primário evita exigir SeAssignPrimaryTokenPrivilege. Integridade média e grupo administrativo
  ausente confirmados inclusive no processo filho suspenso. O primeiro gate
  Windows recusou a classificação de elevação do token SAFER; acrescentado filtro
  explícito CreateRestrictedToken, confirmação de TokenHasRestrictions, grupos
  Administradores/Power Users e grupos privilegiados conhecidos desativados, e remoção de todos os privilégios
  exceto SeChangeNotifyPrivilege. A evidência é de direitos efetivos, não apenas
  do metadado de elevação UAC. Teste exige recusa de abrir HKLM SOFTWARE com
  KEY_SET_VALUE (sem escrever nada). Para evitar falha de inicialização do
  console oculto com o token filtrado (documentada no
  [deepseek-harness](https://github.com/deepseek-ai/deepseek-harness/discussions/9238)
  e nas [flags Win32](https://learn.microsoft.com/windows/win32/procthread/process-creation-flags)),
  executar com DETACHED_PROCESS, SW_HIDE e pipes explícitos. Job Object
  KILL_ON_JOB_CLOSE associado na criação; herança exclusivamente stdin/out/err;
  argumentos diretos, sem shell. O auxiliar usa o próprio executável empacotado
  e devolve saída/código de saída. Se o token não puder ser comprovado, não
  existe fallback administrativo. SMART e operações realmente administrativas
  não mudam. Mantém a confirmação existente da procedência, sem acrescentar pop-up.
- Limites: APIs exigem Windows 10/11; conta é a do WinOptimus (não troca credenciais
  se UAC foi autorizado com outra conta); política de execução local e destinos
  protegidos podem recusar. Menor privilégio não autentica binário ou faz sandbox.
- Aceitação: teste nativo partindo de admin, token médio sem Administradores,
  stdout/stderr e saída 7 usando o interpretador base, não o launcher de venv
  do CPython (cria seu próprio Job e instala handler de console); validação
  adicional com cmd.exe nativo e FFmpeg real (whoami consulta LSA e foi
  recusado pelo filtro no runner); o shim Chocolatey também falhou após o
  cmd.exe passar. O instalador Chocolatey renomeia o diretório para
  tools/ffmpeg/bin: preferir o executável real (também Scoop), e ligar todos
  os testes ao binário real; pastas de fixture exclusivas com ACL herdada
  do perfil (não mudar ACLs existentes), pois mkdtemp/0700 elevado concede
  OWNER RIGHTS ao grupo Administradores
  ([CPython #157876](https://github.com/python/cpython/issues/157876)); terminar auxiliar encerrar filho; conversões reais
  nos dez formatos existentes. Prova do auxiliar PyInstaller GUI **empacotado**
  executando FFmpeg -version com saída capturada antes da publicação.
  Não aprovar se algum teste falhar; não trocar por execução elevada.

## 4. Teste nativo de recuperação obrigatório
- Causa: publicação chamava o teste integrado, mas sem
  WINOPTIMUS_TEST_RECUPERACAO=1; workflow especializado já tinha o opt-in.
- Fonte: [DiskPart](https://learn.microsoft.com/windows-server/administration/windows-commands/diskpart),
  [Get-DiskImage](https://learn.microsoft.com/powershell/module/storage/get-diskimage),
  o próprio `validar-recuperacao.yml` e `testar_recuperacao.py`.
- Solução: habilitar somente no runner descartável de publicação. Reutilizar as
  verificações de caminho de imagem, BusType, disco RAW não-sistema e identificador
  antes de inicializar. Alterar formatos MBR/GPT nos VHDs isolados, nunca no host.
- Aceitação: todo fluxo de recuperação nativo e hash idêntico; se falhar,
  nenhuma geração ou publicação estável. Não substituir teste por simulação.

## 5. Inventário de programas em tempo real
- Causa: PainelProgramas só iniciava consulta ao abrir ou clicar Atualizar.
- Fontes: [QTimer](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QTimer.html),
  [QTableWidget](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QTableWidget.html).
  O buscador existente já usa QTimer de 60 s e worker de consulta; reaproveitar
  padrões de QThread/Tarefa e inventário do Registro. WinGet não é fonte única.
- Solução: timer 60 s apenas na aba Programas instalados visível; uma consulta
  somente leitura por vez, sem WinGet se dados idênticos em qualquer ordem.
  Quando há mudança, consultar fontes WinGet e reconciliar linhas e ações por
  identidade; preservar itens e widgets idênticos, filtro, seleção e scroll.
  Marcas de registros alterados são descartadas. Consultas de fundo não bloqueiam
  ações explícitas; se uma ação/consulta começa, o resultado antigo é descartado.
  Falhas do Registro mantêm último inventário; falha WinGet remove somente a
  associação não confirmada. Nenhuma instalação, atualização ou remoção automática.
- Limites: pesquisa local não detecta catálogo WinGet novo sem mudança no Registro;
  atualização manual permanece disponível. Um worker iniciado pode concluir depois
  de ocultar a aba; não iniciar novos, descartar resultados fora dela.
- Aceitação: QTableWidget real, alterações de nome/versão/identidade, remoção e
  adição, filtro/scroll/seleção e widgets estáveis, erro, timer desligado ao ocultar,
  nenhum worker concorrente, descartar resposta após operação explícita.

## 6. Automação, dependências, documentação
- Causa: etapa única de limpeza de homologações falhou depois de publicar 1.4.24
  por falta de contexto de repositório. Os seis artefatos já foram removidos
  manualmente; a tarefa específica e exceções por versão não têm função agora.
  Actions v4/v5 com Node 20 emitiram alertas de depreciação (runner Node 24).
  Rust já usava --locked mas gerava lock a cada build; auditoria Python existente.
- Fontes: [gh release view](https://cli.github.com/manual/gh_release_view),
  [actions/checkout changelog](https://github.com/actions/checkout/blob/main/CHANGELOG.md),
  [setup-python](https://github.com/actions/setup-python), [upload-artifact](https://github.com/actions/upload-artifact/releases),
  [download-artifact](https://github.com/actions/download-artifact/releases),
  [Cargo FAQ](https://doc.rust-lang.org/cargo/faq.html),
  [RustSec cargo-audit](https://github.com/RustSec/rustsec/tree/main/cargo-audit).
  Inspecionados action.yml nos SHAs fixados; todos declaram Node 24.
- Solução: remover apenas job obsoleto, branch de push de homologação e exceções
  antigas; manter geração e publicação condicionadas, recuperação genérica de
  artefato validado, manifestos, hashes, testes de migração e proteções.
  Ações oficiais fixadas a SHA (checkout v5, setup-python v6, upload v6, download
  v7); auditor RustSec pré-compilado oficial v0.23.0, ZIP com SHA-256 verificado;
  auditoria do lock efetivo antes de compilar; guardar freeze Python e lock/auditorias
  como evidência. README atualizado.
- Limite: não inventar Cargo.lock ou versões Python que não foram extraídas do
  build estável. Na implementação, foi recuperado do artefato estável 1.4.24 o lock exato
  (31 pacotes, SHA-256 ddda1fc12a7b9eb54298afdfae3e60955cfc19fd270c97af509f23ee5d05709a).
  O manifesto foi comparado ao digest oficial da release; o blob e o conteúdo
  descompactado passaram na verificação de tamanho e SHA-256. CI exige o lock
  versionado e não o regenera. A primeira auditoria nativa detectou
  [RUSTSEC-2025-0020](https://rustsec.org/advisories/RUSTSEC-2025-0020.html) e
  [RUSTSEC-2026-0177](https://rustsec.org/advisories/RUSTSEC-2026-0177.html) no
  PyO3 0.23.5. Atualização dirigida via Cargo para 0.29.3 (25 pacotes), sem
  alterar windows-sys ou o algoritmo do índice. Conforme
  [guia de migração](https://pyo3.rs/v0.29.3/migration.html), Python::detach
  preserva a liberação do GIL; módulo declara gil_used=true, API_VERSION=1.
  Cargo check --locked aprovado em Linux e x86_64-pc-windows-msvc; extensão
  release carregada no Python 3.12 e varredura real de árvore descartável.
  Auditoria RustSec local contra base 55fbfd28e673c42dbf029e5ad0271f8b8c68d22f:
  zero vulnerabilidades e avisos. Manter faixas Python e registrar freeze efetivo. Auditoria não
  afirma inexistência de vulnerabilidades; bloqueia vulnerabilidades detectadas.
- Aceitação: YAML e invariantes estáticos, teste real do fluxo no runner,
  pip-audit/RustSec aprovados, mesmo protocolo legado (1.3.13 e estáveis recentes),
  uma compilação e verificação dos assets antes de publicar.

## Evidências locais e portão de publicação
- Cópia dos 160 arquivos textuais da base GitHub, nenhum push ou commit remoto.
- Executados 64 testes de capacidade/mapa/FlashTester: 62 passaram e 2 reservados
  para Windows. Inclui nova regressão de isolamento da consulta MBR.
- Executados 20 testes de consultas e do protocolo incremental: 20 passaram.
- Backup simulado aprovado; casos MBR e inventário em funções reais isoladas
  aprovados. Sintaxe Python e sete YAMLs aprovados, diff sem erros de espaço.
- Limitação local: Linux sem PowerShell; Qt e Cargo foram instalados para
  ampliar a evidência. Teste de recuperação simulado e UI real Qt offscreen
  passaram; teste incremental isolado de inventário passou com winreg simulado.
  Candidatos Windows anteriores aprovaram segurança, backup .reg, FFmpeg real,
  cancelamento e homologação FlashTester. Não confundir com instalação final. Os novos testes
  Windows (token, Registro, Qt, recuperação VHD, pacote, migração) são portões
  obrigatórios na publicação, além dos anteriores. Se falhar, interromper.

## Implementação e publicação
- Usar branch temporária validacao-winoptimus/1.4.25; build e todos os testes
  antes de mover main. A publicação em main reutiliza o artefato da execução
  validada somente se o mesmo SHA tiver sido aprovado (sem recompilar).
- As regressões alteradas são agrupadas antes da compilação pesada do FlashTester;
  todo erro é acumulado e bloqueia a geração.
- O lock do motor de capacidade continua o do FlashTester upstream, já fixado pelo SHA.
