# WinOptimus 1.3.13

WinOptimus é um aplicativo gratuito de manutenção, limpeza, diagnóstico e gerenciamento de programas do Windows.
Baixe sempre a distribuição oficial: **[WinOptimus-Setup.exe](https://github.com/RaimundoAlexandre/Central-Manutencao/releases/latest/download/WinOptimus-Setup.exe)**. Não pague por cópias apresentadas como oficiais. Código próprio: MIT.

### Busca de arquivos
O índice local registra apenas nomes, caminhos, tamanhos e datas. A primeira indexação
(ou migração de formato) é manual; enquanto a janela está aberta, a atualização automática
consulta unidades já indexadas a cada 15 minutos desde a última atualização. Não há serviço
em segundo plano com a janela fechada. A busca não lê o conteúdo dos arquivos.

### Atualizações
A 1.3.3 migra instalações anteriores pelo instalador existente. A partir dela, o atualizador integrado utiliza o manifesto do GitHub, confere seu digest HTTPS e o SHA-256 dos arquivos, reutiliza arquivos locais e prepara uma geração candidata em App/A ou App/B. Ativa somente após a inicialização. Se interrompida antes da ativação, a geração antiga permanece ativa. Dados e Ferramentas ficam fora de App. O launcher mínimo mantém o atalho estável. O instalador completo permanece disponível para instalações novas e reparos. O GitHub Actions publica os arquivos e manifesto de forma conjunta, após validação. O protocolo 1 confia no repositório oficial e não tem assinatura independente. A base de compatibilidade garantida passa a ser a 1.3.13: preservar seu protocolo e layout de instalação nas versões seguintes; a publicação testa o salto direto de até três versões estáveis anteriores a partir dessa base. Para versões mais antigas com falha de atualização, use o instalador oficial na mesma pasta após copiar Dados e Ferramentas para segurança. Alterações futuras no launcher de recuperação exigem migração compatível explícita.

**Instalação atual:** leia LEIA-ME.txt. As instruções abaixo referentes à versão 1.3 são históricas.

Esta branch mantém os atalhos da versão 1.2. A versão estável permanece na branch principal.
Para testar, execute `Gerar-instalador.vbs` no Windows x64 com Python 3.12 e use a pasta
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
3. Execute `Gerar-instalador.vbs`. O script cria um ambiente virtual, instala dependências e gera a distribuição com PyInstaller e Inno Setup.
4. Abra `dist\Central` e copie **a pasta Central inteira** para o local desejado, inclusive a pasta `_internal`.
5. Execute `Central.exe` e autorize o UAC. A distribuição compilada não exige Python no computador de destino.

## Como utilizar

- Passe o mouse sobre os botões para consultar a descrição de cada recurso.
- Comece pelo painel inicial e pelas informações de hardware. Selecione a categoria correspondente à manutenção desejada.
- Em Programas, pesquise pelo nome ou consulte atualizações; marque os pacotes desejados e confirme. O WinGet precisa estar disponível e alguns instaladores exigem interação ou internet.
- Em Histórico, consulte os resultados; clique duas vezes em uma linha para ver detalhes. Um comando solicitado não significa necessariamente que a operação foi concluída.
- Ferramentas externas são opcionais. O aplicativo detecta executáveis na pasta Ferramentas, PATH e locais conhecidos. Quando ausentes, oferece localizar o executável ou abrir a página oficial. Nenhum desses binários é distribuído pelo projeto.

## Segurança e portabilidade

A aplicação exige privilégios administrativos. Utilize somente cópias e executáveis confiáveis. Revise as categorias de limpeza e faça backup antes de reparos ou alterações importantes. Não limpe Prefetch rotineiramente: o Windows gerencia esse cache. Alterações de rede podem interromper a conexão; consulte e guarde os valores anteriores. O gpedit.msc depende da edição do Windows.

Preserve as pastas Dados e Ferramentas antes de recompilar ou substituir a distribuição. Não publique logs pessoais. Recursos locais funcionam offline; WinGet e outras operações online exigem conexão.

## Validação

Execute `python testar.py` após instalar as dependências. Os testes simulados não substituem a validação em Windows real. Consulte também [LEIA-ME.txt](LEIA-ME.txt).

## Autor

**Raimundo Alexandre** — [Perfil no GitHub](https://github.com/RaimundoAlexandre).



### Revisão incremental de 22/12/2026

Extraia o ZIP completo e execute Gerar-instalador.vbs no Windows (Python x64 3.10+,
preferencialmente 3.12). O arquivo copia apenas os componentes autorizados na lista de compilação para o
aplicativo portátil. Os executáveis de mídia e de SMART são opcionais e não acompanham o ZIP;
se não estiverem disponíveis, o aplicativo oferece os links oficiais. Testes visuais não bloqueiam a
compilação e não foi realizada compilação remota.

- Registro: referências inválidas em App Paths, Run e desinstaladores órfãos,
  nas visões disponíveis do Registro. Revisão e revalidação antes de excluir.
  Não há backup automático, nem exclusão indiscriminada de COM/DLL.
- Resíduos: evidências do histórico MSI recente e de desinstalações realizadas
  pela ferramenta; correspondências exatas e revisão antes de mover para a Lixeira.
  Não identifica automaticamente todos os resíduos antigos e não remove pastas
  compartilhadas ou relacionadas a programas ainda instalados.
- Desinstalar com WinGet: seleção de pacotes, registro do inventário removido,
  revisão de possíveis resíduos; desinstalação clássica permanece disponível.
- Limpeza seletiva: mais categorias, resumo do espaço, seleção e confirmação.
- Armazenamento: lista de unidades e opção de pasta, arquivos grandes, duplicados,
  pastas vazias; sem exclusão automática.
- Discos: contadores nativos e smartctl portátil, incluindo dados SMART ATA/NVMe
  quando o controlador os fornece. Não inventa porcentagem de saúde.
- Hardware: cartões por componente, texto formatado e exportação.
- Defender: consulta estado, timestamps e detecções durante a verificação.
- SFC/DISM: diagnóstico e etapas de reparo confirmadas.
- WinGet: catálogo progressivo; a busca anterior é alias interno do instalador.
- Idioma automático e manual PT/EN/ES/FR/DE para a interface principal;
  detalhes de operações e algumas janelas ainda estão em português.
- Tor Browser: seleção e abertura pelo desktop sem elevação quando já instalado;
  não acompanha o ZIP, não é VPN e não protege o tráfego geral.
- WinFR: integração com o aplicativo oficial da Microsoft, que deve estar
  instalado via Store. Origem/destino distintos; sem garantia de recuperação.

**Limitações:** ferramentas opcionais não acompanham o pacote; o aplicativo reconhece cópias locais e oferece o download oficial apenas se necessário.
As dependências Python são instaladas pelo BAT durante a compilação. Binários
Windows e ações administrativas não foram executados neste ambiente Linux;
foram conferidos sintaxe Python, abertura das páginas e seleção do catálogo.

### 1.3.2 — atualização automática

O workflow Publicar WinOptimus gera o instalador no Windows, verifica o SHA-256 e publica a nova versão quando versao.py muda em main. Também pode ser acionado manualmente. Versões publicadas não são sobrescritas.
