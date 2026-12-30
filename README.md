# WinOptimus

WinOptimus é um aplicativo gratuito de manutenção, limpeza, diagnóstico e gerenciamento de programas do Windows.
Baixe sempre a distribuição oficial: **[WinOptimus-Setup.exe](https://github.com/RaimundoAlexandre/Central-Manutencao/releases/latest/download/WinOptimus-Setup.exe)**. Não pague por cópias apresentadas como oficiais. Código próprio: MIT.

### Busca de arquivos
O índice local registra apenas nomes, caminhos, tamanhos e datas. A primeira consulta inicia a indexação quando necessário. Enquanto a janela de busca está
aberta, a atualização incremental usa o diário USN em NTFS a cada 60 segundos quando disponível,
com atualização convencional a cada 15 minutos como alternativa. Não há serviço
em segundo plano com a janela fechada. A busca não lê o conteúdo dos arquivos.

### Atualizações
A 1.3.3 migra instalações anteriores pelo instalador existente. A partir dela, o atualizador integrado utiliza o manifesto do GitHub, confere seu digest HTTPS e o SHA-256 dos arquivos, reutiliza arquivos locais e prepara uma geração candidata em App/A ou App/B. Ativa somente após a inicialização. Se interrompida antes da ativação, a geração antiga permanece ativa. Dados e Ferramentas ficam fora de App. O launcher mínimo mantém o atalho estável. O instalador completo permanece disponível para instalações novas e reparos. O GitHub Actions publica os arquivos e manifesto de forma conjunta, após validação. O protocolo 1 confia no repositório oficial e não tem assinatura independente. A base de compatibilidade garantida passa a ser a 1.3.13: preservar seu protocolo e layout de instalação nas versões seguintes; a publicação testa o salto direto de até três versões estáveis anteriores a partir dessa base. Para versões mais antigas com falha de atualização, use o instalador oficial na mesma pasta após copiar Dados e Ferramentas para segurança. Alterações futuras no launcher de recuperação exigem migração compatível explícita.

### Interface e manutenção

- Painel inicial com telemetria e análise rápida iniciada pelo usuário, índice orientativo e detalhes em rolagem independente; 13 páginas com temas claro e escuro.
- Limpeza, reparo, armazenamento, aplicativos, rede, ferramentas e histórico organizados por finalidade. Ctrl+K abre ferramentas e favoritos.
- O inventário de programas instalados é consultado a cada 60 segundos enquanto a aba está aberta. Apenas alterações reais renovam as linhas e os vínculos WinGet; nenhum aplicativo é atualizado automaticamente.
- A limpeza de referências do Registro salva os valores afetados em Dados/backup-registro antes de excluir; a visão 32/64 consta no nome do .reg. Revise antes de importar manualmente.
- Alterações do Windows são revisadas antes de serem aplicadas. A central de reversão reúne os registros reversíveis existentes, sem prometer desfazer operações irreversíveis.
- Algumas opções avançadas continuam nas ferramentas oficiais do Windows. O gerenciador integrado permite dividir volumes NTFS básicos, inclusive o Windows quando elegível, e reincorporar partições contíguas, além de criar, formatar e excluir volumes de dados elegíveis. Limpeza integral restrita a discos secundários identificados, com proteção de dependências do sistema, confirmação e backup. A verificação de capacidade usa arquivos exclusivos em mídia removível vazia, com aviso de risco e cobertura real; não certifica a marca.
- Recuperação integrada de arquivos excluídos por metadados NTFS, FAT32 e exFAT, com seleção em lote, busca por unidade ou pasta (incluindo Imagens, Documentos e Downloads) e destino em disco físico distinto. A busca da Lixeira esvaziada tenta identificar nomes e caminhos originais pelos pares $I/$R ainda disponíveis.

**Instalação e desenvolvimento:** consulte [LEIA-ME.txt](LEIA-ME.txt). Os registros abaixo são históricos; não use as instruções antigas de instalação para atualizar o app atual.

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
- Recuperação: interface própria e motor The Sleuth Kit 4.15.0 incluído no pacote, com fonte e licenças originais. Leitura da origem; destino em disco físico distinto. Registros excluídos podem estar comprometidos pelo TRIM ou sobrescrita; não há garantia de integridade nem busca por assinaturas sem metadados.

**Limitações:** ferramentas opcionais não acompanham o pacote; o aplicativo reconhece cópias locais e oferece o download oficial apenas se necessário.
As dependências Python são instaladas pelo BAT durante a compilação. Binários
Windows e ações administrativas não foram executados neste ambiente Linux;
foram conferidos sintaxe Python, abertura das páginas e seleção do catálogo.

### 1.3.2 — atualização automática

O workflow Publicar WinOptimus gera o instalador no Windows, verifica o SHA-256 e publica a nova versão quando versao.py muda em main. Também pode ser acionado manualmente. Versões publicadas não são sobrescritas.
