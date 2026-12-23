# Manutenção do WinOptimus

- Documente módulos, classes, funções e métodos novos ou modificados, em português claro.
- Explique responsabilidades, parâmetros e retornos não óbvios, motivos das decisões, limites e efeitos colaterais. Prefira comentários úteis a repetir instruções evidentes.
- Documente especialmente confirmações de segurança, tarefas em segundo plano, operações administrativas e o protocolo de atualização.
- Preserve o visual aprovado, as funções existentes e a atualização direta a partir da versão 1.3.13 (protocolo retrocompatível; valide automaticamente até as três últimas versões estáveis anteriores elegíveis, sem casos especiais por versão). Valide as mudanças proporcionalmente ao risco, sem publicar uma versão apenas por reorganização ou documentação.
- Para mudanças visuais, reproduza os modelos aprovados: leiaute específico por ferramenta, cartões compactos, ícones, duas colunas quando apropriado, tema claro/escuro. Use tema.py e componentes.py; não transforme consultas curtas em tabelas extensas. A validação de layout deve incluir capturas dos widgets reais, não apenas mocks ou testes de importação.
- Abrir uma interface ou consultar dados não exige confirmação. Uma alteração recebe revisão no ponto de execução; operações destrutivas exigem identificação do alvo e proteção adicional. Não duplique confirmações.
- Referências visuais oficiais pós-1.3.11: catálogo de aplicativos em duas colunas; Aplicativos nativos com categorias; Som e Adaptadores em cartões; Informações de rede com campos por interface; avaliação WinSAT com notas e barras; Manutenção personalizada em quatro cartões. Manter o desenho do catálogo e de telas aprovadas, não substituir por tabelas genéricas.

- A modernização segue o inventário e os critérios de aceitação de `docs/MODERNIZACAO.md`; não publicar etapas isoladas.

- Antes de implementar, registre uma ficha por item: causa, documentação oficial, projetos semelhantes e falhas conhecidas, solução escolhida, limites, segurança e critérios de aceitação. Só pesquise novamente durante a implementação se surgir uma dúvida indispensável.
- Execute mudanças incrementais por etapas, sem abandonar itens aprovados. Faça validação funcional e visual exclusivamente no Windows, proporcional ao risco; não compile nem publique etapas intermediárias.
- Em operações demoradas, mostre atividade atual, tempo decorrido e progresso medido; quando não houver denominador válido, use barra indeterminada. Informe resultados reais, inclusive falhas, sem estimativas enganosas ou confirmações redundantes.
