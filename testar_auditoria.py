"""Regressões da etapa 08: sem tocar no Registro, em discos reais ou no atualizador ativo."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QDialog
from central import Window
from tela_atualizacao import Tela
from buscar_arquivos import TelaBusca
import historico
import ferramentas
import otimizacoes
import atualizador

# Dados externos não podem provocar execução de outro binário.
with TemporaryDirectory() as tmp:
    invalido=Path(tmp)/"outro.exe"
    assert not ferramentas._nome_valido("ff",invalido)
    with patch.object(ferramentas,"_saved",return_value={"ff":str(invalido)}),patch.object(ferramentas,"_valid",return_value=False) as verificar,patch.object(ferramentas,"_path_dirs",return_value=[]):
        assert ferramentas.localizar("ff") is None
        assert all(c.args[0]!=invalido for c in verificar.call_args_list)
    assert ferramentas._nome_valido("chip",Path("3DP_Chip_v1.exe"))

# Uma resposta estruturalmente inválida deve falhar de forma controlada.
for dados in ([],{"tag_name":"v99.0.0","assets":{}},{"tag_name":99}):
    with patch.object(atualizador,"_ler",return_value=json.dumps(dados).encode()):
        try:atualizador.consultar_incremental(Path("."))
        except atualizador.AtualizacaoErro:pass
        else:raise AssertionError("Metadados inválidos aceitos.")

# Chaves desconhecidas não podem encerrar a transação ou escrever no Registro.
sid="S-1-5-21-1";ctx=(sid,26100,True)
with TemporaryDirectory() as tmp,patch.object(otimizacoes,"contexto",return_value=ctx),patch.object(otimizacoes,"caminho",return_value=Path(tmp)/"diario.json"),patch.object(otimizacoes,"ler",return_value=None),patch.object(otimizacoes,"gravar") as gravar:
    _,ok,erros=otimizacoes.aplicar(sid,{"desconhecido":(None,1,False)})
    assert not ok and erros
    gravar.assert_not_called()

app=QApplication([])
# A montagem de 500 linhas percorre a tabela apenas uma vez, mantém ordem e filtros.
with TemporaryDirectory() as tmp:
    path=Path(tmp)/"historico.jsonl"
    path.write_text("".join(json.dumps([str(i), "Reparar Windows","Concluído", "Detalhes"])+"\n" for i in range(505)),encoding="utf8")
    chamadas=[]
    def filtro(self,*args):
        chamadas.append(1)
        return historico.filtrar_historico(self,*args)
    with patch("janela.DATA",Path(tmp)),patch.object(Window,"filtrar_historico",filtro):
        w=Window(False)
        assert len(chamadas)==1 and w.table.rowCount()==500
        assert w.table.item(0,0).text()=="504" and w.table.item(499,0).text()=="5"
        w.history_query.setText("504")
        assert not w.table.isRowHidden(0) and w.table.isRowHidden(1)
        w.history_query.clear()
        # Reversão impede criar uma nova seleção pendente enquanto o worker atua.
        p=w.painel_otimizacoes
        p.receber((sid,{k:(None,None,None) for k in otimizacoes.AJUSTES}))
        with patch.object(w,"worker"),patch.object(w,"complete"),patch.object(w.painel_reversao,"carregar"),patch.object(p,"carregar"):
            w.dispatch("Reversão","reversao",lambda:None)
            assert not p.isEnabled() and not p.rows["tarefas"][1].isEnabled()
            w.handle(("Concluído","Teste"))
            assert p.isEnabled() and not w.busy
        # Cancelamento recebido entre o resultado do worker e seu sinal finished.
        with patch("tela_atualizacao.QTimer.singleShot"):
            dlg=Tela(w)
        dlg.release=SimpleNamespace(tag="v99.0.0")
        stop=Event();stop.set()
        dlg.worker=SimpleNamespace(cancelar=stop,deleteLater=lambda:None)
        dlg.receber(Path(tmp)/"App/B")
        dlg.finalizar()
        assert dlg.result()!=QDialog.Accepted and dlg.instalador is None
        assert dlg.acao.isEnabled()
        dlg.close()
        # Um cache adulterado não autoriza acesso a caminhos externos.
        busca=TelaBusca(w);busca.first=False
        arquivo=Path(tmp)/"historico.jsonl"
        busca.selected_volumes={arquivo.anchor:"volume"}
        assert busca.caminho_local(arquivo)
        with patch("buscar_arquivos.ntfs.safe_parent",return_value=False),patch("buscar_arquivos.ntfs.row_for") as ler:
            assert not busca.caminho_local(arquivo)
            ler.assert_not_called()
        busca.selected_volumes={}
        with patch("buscar_arquivos.ntfs.safe_parent") as pais:
            assert not busca.caminho_local(arquivo)
            pais.assert_not_called()
        busca.reject();w.close()
print("Auditoria: metadados, ferramentas, ajustes, histórico, reversão e cancelamento aprovados.")
