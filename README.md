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
