# WinOptimus 1.3 • Prévia de desenvolvimento

Esta branch mantém os atalhos da versão 1.2. A versão estável permanece na branch principal.
Para testar, execute `Compilar.bat` no Windows x64 com Python 3.12 e use a pasta
`dist/WinOptimus` separada da instalação anterior. Não substitua a versão estável.

- **Ctrl+K** pesquisa ferramentas e permite marcar favoritos em `Dados/favoritos.json`.
- **Programas** oferece catálogo local e pesquisa complementar pelo WinGet. Revise os IDs antes de instalar.
- **Instalações e atualizações** mostram a etapa atual e o resultado por pacote. É possível interromper
  a fila depois da operação em curso. O histórico recebe o resumo, sem a saída detalhada do instalador.
- **Otimização → Manutenção personalizada** reúne as verificações de rede, discos, DISM, SFC e sistema
  de arquivos. Revise a seleção antes de iniciar. A conclusão do comando não garante a ausência de erros.
- **Ferramentas** gera QR Code offline. O conteúdo não entra no histórico.
- **Limpeza → Limpeza seletiva** examina somente o perfil local, sem percorrer subpastas.
  Inclui arquivos .tmp e .temp em Temp com 7 dias ou mais e, após 30 dias, caches de ícones
  e miniaturas do Explorer e arquivos .dmp em CrashDumps. Os prazos usam a última modificação.
  Nenhum arquivo vem marcado. A confirmação final autoriza exclusão permanente, sem Lixeira.
  Arquivos em uso, alterados ou redirecionados são ignorados. O histórico mostra apenas totais.
  O tamanho lógico pode diferir do espaço liberado e o Windows pode recriar os caches.
- **Limpeza** analisa uma pasta em modo de leitura. O cálculo de duplicatas é opcional.
- **Diagnóstico** consulta a saúde dos discos e abre o MRT quando disponível.
- **Rede** consulta a configuração local. Conectividade externa exige teste separado.
- **Otimização** verifica DISM e SFC. A imagem só pode ser reparada após confirmação.
  Leia o resultado do SFC antes de decidir se usa o reparo individual.

Execute `python testar.py` com as dependências instaladas. Os testes usam uma interface fora da tela
e simulações para operações do Windows. Não validam reparos reais nem substituem testes em uma máquina virtual.
Esta prévia cobre parte das 37 melhorias planejadas. As instruções abaixo são da versão anterior.

---

# Central de Manutenção — 1.2

![Ícone da Central de Manutenção](central.png)

Aplicativo portátil em português para diagnóstico, manutenção e administração do Windows. Reúne ferramentas nativas do sistema em uma interface gráfica, sem exigir a memorização de comandos. Desenvolvido em Python e PySide6 por [Raimundo Alexandre](https://github.com/RaimundoAlexandre).

## Funcionalidades

| Categoria | Recursos |
| --- | --- |
| Início | Monitoramento de CPU, GPU, RAM, armazenamento e rede, quando disponível |
| Diagnóstico | Hardware, SFC, DISM, disco, memória, MSInfo32, DirectX e versão do Windows |
| Limpeza | Arquivos temporários, limpeza de disco, lixeira e acesso à pasta Prefetch |
| Otimização | Otimização de discos, inicialização, energia, hibernação e gráficos |
| Rede | Adaptadores, IP, MAC, DNS, ping, conexões e propriedades avançadas |
| Programas | Consulta, busca, instalação e atualização de múltiplos pacotes via WinGet; desinstalação pelo Windows |
| Ferramentas | Atalhos administrativos, políticas de grupo e executáveis locais opcionais |
| Histórico | Registros locais, detalhes das operações e exportação de informações |

## Tutorial de instalação e compilação

1. Baixe o [código-fonte em ZIP](https://github.com/RaimundoAlexandre/Central-Manutencao/archive/refs/heads/main.zip) e extraia em uma pasta confiável.
2. Em um Windows 10 ou 11 x64, instale o [Python 3.12 x64](https://www.python.org/downloads/) com pip. A compilação exige internet.
3. Execute `Compilar.bat`. O script cria um ambiente virtual, instala dependências, executa os testes e gera a distribuição com PyInstaller.
4. Abra `dist\Central` e copie **a pasta Central inteira** para o local desejado, inclusive a pasta `_internal`.
5. Execute `Central.exe` e autorize o UAC. A distribuição compilada não exige Python no computador de destino.

## Como utilizar

- Passe o mouse sobre os botões para consultar a descrição de cada recurso.
- Comece pelo painel inicial e pelas informações de hardware. Selecione a categoria correspondente à manutenção desejada.
- Em Programas, pesquise pelo nome ou consulte atualizações; marque os pacotes desejados e confirme. O WinGet precisa estar disponível e alguns instaladores exigem interação ou internet.
- Em Histórico, consulte os resultados; clique duas vezes em uma linha para ver detalhes. Um comando solicitado não significa necessariamente que a operação foi concluída.
- Em Ferramentas, o 3DP Chip e o DirectX são opcionais. Coloque os executáveis originais `3DP_Chip.exe` e `dxwebsetup.exe` (ou `DXSETUP.exe` com seus arquivos associados) na pasta Ferramentas. Não são distribuídos pelo projeto.

## Segurança e portabilidade

A aplicação exige privilégios administrativos. Utilize somente cópias e executáveis confiáveis. Revise as categorias de limpeza e faça backup antes de reparos ou alterações importantes. Não limpe Prefetch rotineiramente: o Windows gerencia esse cache. Alterações de rede podem interromper a conexão; consulte e guarde os valores anteriores. O gpedit.msc depende da edição do Windows.

Preserve as pastas Dados e Ferramentas antes de recompilar ou substituir a distribuição. Não publique logs pessoais. Recursos locais funcionam offline; WinGet e outras operações online exigem conexão.

## Validação

Execute `python testar.py` após instalar as dependências. Os testes simulados não substituem a validação em Windows real. Consulte também [LEIA-ME.txt](LEIA-ME.txt).

## Autor

**Raimundo Alexandre** — [Perfil no GitHub](https://github.com/RaimundoAlexandre).


### WinOptimus 1.3 — atualização incremental
Execute `Compilar.bat` no Windows. A compilação local não depende do teste visual;
para executá-lo separadamente, use `.buildenv\Scripts\python.exe testar.py`.
O GitHub Actions fica apenas sob acionamento manual. Os 64 comandos originais permanecem.
Novos recursos: revisão de referências App Paths do perfil, uso de RAM, reinício do
Explorer, atualização de ícones, consulta privada de perfis Wi-Fi, detalhes de
aplicativos, desinstalação WinGet, revisão manual de resíduos, conversão/download
autorizado, Windows File Recovery e acesso ao site oficial do Tor Browser.
O registro não possui backup/restauração. O WinFR requer instalação da Microsoft
Store e uma segunda unidade; o Tor não é VPN. Os executáveis de mídia são opcionais,
não estão inclusos. A localização completa da interface e a integração automatizada
de Tor e desinstalação profunda não estão concluídas. Nenhuma compilação Windows
foi feita nesta revisão.
