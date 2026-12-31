# Proteção — precisão e legibilidade
Base remota: 2fc28ec59c04380564b08cc5456fd537acc5eded (1.4.28).
Preparação sem publicação ou alteração remota.

## Evidência e pesquisa preventiva
- Screenshot: quatro alertas (exclusão D:, SearchProtocolHost.exe, PowerShell,
  CleanupTemporaryState). A descrição está cortada. Não há argumentos reais,
  evidência de assinatura ou hash dos três itens; não é possível afirmar que
  sejam benignos ou maliciosos a partir do print.
- Microsoft Learn, Windows Search:
  https://learn.microsoft.com/windows/win32/search/-search-indexing-process-overview
  SearchProtocolHost é um hospedeiro de protocolos, não prova de ameaça
  nem garantia de segurança. O nome não deve autorizar exceção automática.
- Microsoft Learn, PowerShell:
  https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_pwsh
  EncodedCommand é uma opção legítima para citações complexas, portanto seu
  uso isolado não confirma malware. Decodificar Base64 UTF-16LE apenas como
  texto, com limite; jamais executar, baixar ou interpretar como script.
- Microsoft Learn, Win32_Process:
  https://learn.microsoft.com/windows/win32/cimwin32prov/win32-process
  Processo identificado por PID, criação, caminho e linha de comando, sem
  confiar apenas em nome/caminho. O próprio PID do coletor é excluído da
  fotografia de processos; nenhum outro processo é automaticamente omitido.
- Microsoft Learn, Defender:
  https://learn.microsoft.com/defender-endpoint/common-exclusion-mistakes-microsoft-defender-antivirus
  Exclusões amplas reduzem cobertura. D: continua Alto; somente autorização
  explícita do usuário reduz a contagem de não autorizados.
- Sysinternals Autoruns:
  https://learn.microsoft.com/sysinternals/downloads/autoruns/
  A assinatura é evidência auxiliar, não autoriza exclusão, ocultação ou
  remoção de arquivo. Nesta correção não é usada lista branca por nome,
  diretório do Windows, fornecedor ou assinatura. Sem novas consultas externas.

## Causas verificadas no código
1. A função de classificação tratava qualquer ocorrência de Temp nos
   argumentos como execução no diretório temporário.
2. EncodedCommand era alerta isolado. O transporte PowerShell do próprio
   aplicativo usa comandos codificados e o inventário incluía seu próprio PID.
3. Comparação de nomes de campanha por substring, não por token.
4. Títulos cortados porque colunas eram dimensionadas com tabela vazia,
   medindo essencialmente o cabeçalho.

## Solução preparada
- Revisão (indício contextual isolado) permanece visível, não é confirmação
  de segurança, não conta no badge de alertas e não permite desabilitar
  tarefas por evidência fraca. Atenção, Alto e Confirmado mantêm alertas.
- Executáveis em Temp, sinais de alteração Defender, uso de interpretadores
  com conteúdo remoto/arquivo executável gravável, comandos codificados não
  inspecionáveis, persistência WMI e caminhos fortes de campanha mantêm
  atenção. Ameaças ativas do Defender e hash malicioso permanecem prioritários;
  não podem ser ignorados. Correção continua individual, revalidada e explícita.
- Prioridade de hash a diretórios indicadores, candidatos fortes e demais
  candidatos; orçamento de arquivos/bytes e monitor de 60 s inalterados.
- Evidência de processos por PID e criação (evita confundir instâncias);
  argumentos são usados em memória para revalidação, sem upload ou gravação.
- Colunas Risco/Problema com larguras iniciais legíveis, Alvo flexível,
  detalhe maior, tooltip e distinção de revisão/risco/autorização.
  A unidade D: aparece como D:\, sem o prefixo interno path|.
- Não assumir que os três itens do print desaparecerão: dependem da evidência
  real; se houver sinais fortes, continuarão como alertas.

## Validação
- testar_protecao_precisao.py executado localmente: sucesso.
  Cobertura: referência Temp vs executável, PowerShell normal/obscurecido,
  payload de configuração simulado, nome similar, WMI, tarefa Microsoft
  sem lista branca, correção fraca bloqueada, IOC, Defender ativo/exclusões,
  múltiplos PIDs, revalidação de identidade e inventário parcial.
- py_compile e git diff --check aprovados.
- Testes adicionados a testar_revisao_segura.py e testar_painel.py; o fluxo
  GitHub Actions já os executa. Capturas Proteção (claro/escuro) adicionadas
  ao artefato existente. PySide6/PowerShell não disponíveis na máquina local;
  validar Qt e consulta real Windows após autorização. Nenhum malware executado.
