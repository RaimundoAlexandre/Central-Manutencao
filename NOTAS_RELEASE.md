## WinOptimus 1.3.3 — transição para atualização incremental

- Última migração prevista por instalador completo para quem utiliza 1.3.2 ou anterior.
- Atualizador integrado compara SHA-256 dos arquivos locais e baixa somente os novos ou alterados.
- Geração candidata preparada separadamente; ativação somente após a inicialização validada.
- Dados, favoritos e ferramentas opcionais continuam fora das gerações atualizáveis.
- GitHub Actions compila, verifica a migração e publica os artefatos a partir da mesma compilação.
- Otimização de RAM: fechamento normal e seletivo de aplicativos de usuário, sem forçar processos.
- Resultados de SFC/DISM mais claros; progresso sem percentuais fictícios; botões proporcionais e janelas compactas.
- Catálogo WinGet: ícones locais e tentativas assíncronas de favicon oficial para aplicativos conhecidos, com cache e alternativa genérica.

O WinOptimus reúne ferramentas para manutenção, diagnóstico e gerenciamento de programas do Windows.
O download oficial é gratuito: [WinOptimus-Setup.exe](https://github.com/RaimundoAlexandre/Central-Manutencao/releases/latest/download/WinOptimus-Setup.exe).
A licença do código próprio permanece MIT.
