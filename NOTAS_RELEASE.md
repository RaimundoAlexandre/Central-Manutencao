## WinOptimus 1.3.9

- Inclui todas as melhorias da 1.3.8 (buscador, identificação de bloqueios, novo posicionamento do atualizador e descrição de reinicializações).
- Buscador: filtros por extensão, tamanho e última modificação; ícones por tipo, tempo de consulta, menu de contexto e cópia de arquivos/caminhos. Primeira indexação ou troca de esquema exige atualizar o índice.
- Sincronização automática enquanto a janela está aberta, após 15 minutos desde a última indexação. A varredura de metadados ocorre em segundo plano e atualiza apenas registros alterados, em transação. Não é monitoramento instantâneo nem serviço residente.
- Revisão de resíduos: tamanhos lógicos estimados (parciais quando necessário), seleção individual e identificação conservadora por histórico e nomes com versão explícita. Remoção ainda exige confirmação e revalidação.
- Corrige conexões SQLite não fechadas explicitamente no Windows. Preserva o protocolo de atualização incremental.
