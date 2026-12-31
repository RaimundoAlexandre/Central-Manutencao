"""Catálogo de navegação independente dos comandos e das legendas traduzidas.

IDs de página não dependem da posição. As chaves de ação existentes continuam
sendo usadas em favoritos, histórico e no despachante de manutenção.
"""
PAGINAS = (('inicio', 'Início', '0'),
 ('manutencao', 'Manutenção', 'clean'),
 ('otimizacao', 'Otimização', 'activity'),
 ('diagnostico', 'Diagnóstico', 'shield'),
 ('protecao', 'Proteção', 'shield'),
 ('programas', 'Programas', 'package'),
 ('sistema', 'Sistema', 'monitor'),
 ('rede', 'Rede', 'network'),
 ('armazenamento', 'Armazenamento', 'disk'),
 ('ferramentas', 'Ferramentas', 'repair'),
 ('historico', 'Histórico', 'history'),
 ('reversao', 'Reversão', 'refresh'),
 ('configuracoes', 'Configurações', 'settings'),
 ('sobre', 'Sobre', '8'))
SECOES = {'manutencao': (('Limpeza e registro', ('Limpeza completa', 'Corrigir referências do registro')),),
 'otimizacao': (('Desempenho e inicialização',
                 ('Inicialização', 'Manutenção personalizada', 'Avaliar desempenho do computador')),
                ('Energia', ('Energia',)),
                ('Jogos e gráficos', ('Jogos e gráficos',))),
 'diagnostico': (('Integridade e reparo',
                  ('Verificar integridade',
                   'Reparar Windows',
                   'Reparar interface',
                   'Memória RAM',
                   'Confiabilidade',
                   'Eventos',
                   'Recuperação do Windows')),
                 ('Periféricos', ('Testar teclado e mouse',)),
                 ('Segurança e recuperação',
                  ('Segurança', 'Verificação rápida', 'Remover malware', 'Ponto de restauração'))),
 'protecao': (('Proteção do sistema', ('Analisar proteção',)),),
 'programas': (('Catálogo e gestão',
                ('Gerenciar aplicativos', 'Instalar aplicativos', 'Aplicativos nativos')),),
 'sistema': (('Sobre o computador',
              ('Hardware',
               'Versão do Windows',
               'Ativação',
               'DirectX • diagnóstico',
               'Recursos')),
             ('Administração',
              ('Windows Update',
               'Dispositivos',
               'Serviços',
               'Agendador',
               'Recursos opcionais',
               'Painel de Controle',
               'Propriedades do sistema',
               'Som',
               'Configurações do mouse',
               'Políticas de grupo',
               'Privacidade do Windows e Office'))),
 'rede': (('Informações e ajustes',
           ('Informações de rede',
            'Adaptadores de rede',
            'Estatísticas',
            'Conexões ativas',
            'Consultar senhas Wi-Fi',
            'Propriedades avançadas')),
          ('Diagnóstico', ('Diagnosticar rede', 'Ping', 'Rotas de rede', 'Limpar cache DNS', 'Dispositivos da rede local'))),
 'armazenamento': (('Análise e saúde', ('Analisar armazenamento','Saúde dos discos')),
                    ('Verificação e reparo', ('Verificar disco','Reparar disco'))),
 'ferramentas': (('Utilitários',
                  ('Gerar QR Code',
                   'Conversor de arquivos',
                   'Renomear arquivos em lote',
                   'Buscar arquivos',
                   'Identificar arquivos bloqueados',
                   'Vídeos e áudios',
                   'Navegação privada com Tor',
                   'Recuperar arquivos apagados')),
                 ('Compatibilidade e desligamento',
                  ('3DP Chip',
                   'Atualizar DirectX',
                   'Agendar desligamento',
                   'Cancelar desligamento'))),
 'configuracoes': (('Dados e instalação',
                    ('Pasta do aplicativo', 'Ferramentas locais', 'Dados e histórico')),)}
INTERNAS = {'Informações do sistema': 'Hardware',
 'Planos de energia': 'Energia',
 'Tela e suspensão': 'Energia',
 'Diagnóstico energético': 'Energia',
 'Hibernação': 'Energia',
 'Modo de Jogo': 'Jogos e gráficos',
 'Xbox Game Bar': 'Jogos e gráficos',
 'Gráficos e HAGS': 'Jogos e gráficos',
 'Reparar barra de tarefas': 'Reparar interface',
 'Atualizar ícones': 'Reparar interface',
 'Buscar pacote': 'Instalar aplicativos'}

INDICES = {chave:i for i,(chave,_,_) in enumerate(PAGINAS)}
NOMES = {chave:nome for chave,nome,_ in PAGINAS}
ICONES = {chave:icone for chave,_,icone in PAGINAS}
GRUPO_ACAO = {acao:pagina for pagina,secoes in SECOES.items()
              for _,acoes in secoes for acao in acoes}
GRUPO_ACAO.update({acao:GRUPO_ACAO[pai] for acao,pai in INTERNAS.items()})


def agrupar(acoes):
    """Valida cobertura total e monta as coleções de compatibilidade numérica."""
    visiveis = [acao for secoes in SECOES.values() for _,itens in secoes for acao in itens]
    if len(set(visiveis)) != len(visiveis) or set(visiveis) & INTERNAS.keys():
        raise ValueError("Ações duplicadas no catálogo.")
    if set(acoes) != set(GRUPO_ACAO):
        raise ValueError("Catálogo de navegação não corresponde às ações.")
    return {INDICES[pagina]:{acao:acoes[acao] for _,itens in secoes for acao in itens}
            for pagina,secoes in SECOES.items()}


def registros_busca(dicas):
    """Inclui nomes internos como termos de busca, mas direciona ao painel-pai."""
    return [(NOMES[pagina],acao,acao,dicas[acao]+
             ("\n"+" / ".join(filhas) if (filhas:=[k for k,p in INTERNAS.items() if p==acao]) else ""))
            for pagina,secoes in SECOES.items() for _,itens in secoes for acao in itens]
