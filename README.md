# Central de Manutenção 1.1

Aplicativo portátil em português para manutenção e diagnóstico do Windows 10 e 11 x64. Desenvolvido por [Raimundo Alexandre](https://github.com/RaimundoAlexandre) com Python e PySide6.

## Como compilar

1. Extraia o código em uma pasta confiável. Use Python 3.12 x64 com pip e acesso à internet.
2. Execute **Compilar.bat**. Ele instala as dependências em ambiente isolado, roda os testes e chama o PyInstaller.
3. Copie a pasta **dist\Central** inteira e abra **Central.exe**. Autorize a elevação administrativa do Windows. O destino dispensa instalação de Python.

Antes de recompilar, mova a distribuição antiga para preservar Dados e Ferramentas. Para migrar, copie essas duas pastas para a distribuição nova com a aplicação fechada. Nunca compartilhe o histórico pessoal em um repositório público.

## Recursos

- Monitoramento, inventário de hardware, SFC, DISM, verificação de disco e relatórios de energia.
- Limpeza pelas ferramentas do sistema, planos de energia e hibernação.
- Configurações de rede compatíveis com o driver, ping, DNS e rastreamento de rota.
- Consulta, instalação e atualização individual por ID no WinGet, quando disponível.
- Atalhos administrativos, histórico local e exportação do inventário.

## Validação

Execute **python testar.py** após instalar as dependências. A suíte verifica a interface sem executar manutenções. Os testes simulados não comprovam a execução no Windows. Verifique no equipamento de destino a elevação, as permissões, o idioma do sistema e o suporte do driver antes de alterar configurações. Consulte LEIA-ME.txt para detalhes.
