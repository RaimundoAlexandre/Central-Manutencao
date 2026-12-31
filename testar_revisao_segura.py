"""Regressões conservadoras: backup do Registro e execução de mídia sem elevação."""
import ctypes
import os
import subprocess
import shutil
import tempfile
from contextlib import contextmanager
import sys
import time
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import registro


def simulados():
    """Confirma ordem backup/exclusão, visão, falha de disco e alteração concorrente."""
    w=MagicMock()
    for k,v in dict(HKEY_CURRENT_USER=1,HKEY_LOCAL_MACHINE=2,KEY_WOW64_32KEY=0x200,
                    KEY_WOW64_64KEY=0x100,KEY_READ=0x20019,KEY_SET_VALUE=2,
                    REG_SZ=1,REG_EXPAND_SZ=2,REG_BINARY=3,REG_DWORD=4,
                    REG_QWORD=11,REG_MULTI_SZ=7,REG_NONE=0).items():setattr(w,k,v)
    e=registro.Entrada(2,0x200,registro.RUN,"Teste",r"C:\Ausente\app.exe",1,"Inicialização")
    w.QueryValueEx.return_value=(e.valor,e.tipo)
    with TemporaryDirectory() as td,patch.dict(sys.modules,{"winreg":w,"sistema":SimpleNamespace(DATA=Path(td))}),patch("registro._verificar",return_value=e):
        def verificar_arquivo(*args):
            backups=list(Path(td).glob("backup-registro/*-reg32.reg"))
            assert len(backups)==1
            conteudo=backups[0].read_text(encoding="utf-16")
            assert "Windows Registry Editor Version 5.00" in conteudo and '"Teste"=' in conteudo
        w.DeleteValue.side_effect=verificar_arquivo
        assert registro.corrigir([e])[0]=="Concluído"
        w.DeleteValue.assert_called_once()
        w.DeleteValue.reset_mock()
        with patch("registro._backup",side_effect=OSError("disco cheio")):
            assert registro.corrigir([e])[0]=="Parcial"
            w.DeleteValue.assert_not_called()
        with patch("registro._snapshot",side_effect=[((e.nome,e.valor,1),),((e.nome,"mudou",1),)]):
            assert registro.corrigir([e])[0]=="Parcial"
            w.DeleteValue.assert_not_called()
        w.DeleteKeyEx.assert_not_called()
        # O backup contém somente o valor analisado, não todas as entradas de Run.
        texto=registro._reg_bytes(w,e,[(e.nome,e.valor,1)]).decode("utf-16")
        assert texto.count("Teste")==1 and "HKEY_LOCAL_MACHINE" in texto
        try:registro._reg_bytes(w,e,[("Não suportado",object(),999)])
        except ValueError:pass
        else:raise AssertionError("Tipo não representável aceito.")
    print("Registro: backup obrigatório, visão e revalidação simuladas aprovadas.",flush=True)


def nativo_registro():
    """Round trip real apenas em chave temporária própria do runner Windows."""
    import winreg as w
    from sistema import SYS
    chave=r"Software\WinOptimus-Teste-"+uuid.uuid4().hex
    valores=[("",r'C:\Teste com "aspas"\app.exe',w.REG_SZ),
             ("Expandir",r"%TEMP%\Teste",w.REG_EXPAND_SZ),("Inteiro",42,w.REG_DWORD),
             ("Q",2**40,w.REG_QWORD),("Lista",["um","dois"],w.REG_MULTI_SZ),
             ("Bytes",bytes(range(64)),w.REG_BINARY),("Múltiplas linhas","linha 1\nlinha 2",w.REG_SZ)]
    with TemporaryDirectory() as td:
        for view,bits in ((w.KEY_WOW64_32KEY,32),(w.KEY_WOW64_64KEY,64)):
            e=registro.Entrada(w.HKEY_CURRENT_USER,view,chave,"",valores[0][1],w.REG_SZ,"Teste",True)
            try:
                with w.CreateKeyEx(e.hive,chave,0,w.KEY_WRITE|view) as k:
                    for n,v,t in valores:w.SetValueEx(k,n,0,t,v)
                with w.OpenKey(e.hive,chave,0,w.KEY_READ|view) as k:
                    antes=registro._snapshot(w,e,k)
                p=registro._backup(w,e,antes,Path(td));assert p.name.endswith(f"-reg{bits}.reg")
                w.DeleteKeyEx(e.hive,chave,view,0)
                subprocess.run([str(SYS/"reg.exe"),"import",str(p),f"/reg:{bits}"],capture_output=True,check=True,timeout=15)
                with w.OpenKey(e.hive,chave,0,w.KEY_READ|view) as k:
                    assert registro._snapshot(w,e,k)==antes
            finally:
                try:w.DeleteKeyEx(e.hive,chave,view,0)
                except FileNotFoundError:pass
    print("Registro: restauração .reg nativa, tipos e visões 32/64 aprovados.",flush=True)


@contextmanager
def pasta_usuario_teste():
    """Diretório exclusivo com ACL herdada do perfil de teste, sem editar ACLs.

    mkdtemp usa 0700: no Windows elevado, OWNER RIGHTS pode ser Administradores.
    Uma pasta normal na área temporária do usuário representa o destino real.
    """
    p=Path(tempfile.gettempdir())/("winoptimus-midia-"+uuid.uuid4().hex)
    p.mkdir(mode=0o777)
    try:yield str(p)
    finally:shutil.rmtree(p)



def nativo_processo():
    """Testa token real, stdout/stderr, código e cancelamento da árvore de processos."""
    import psutil
    assert ctypes.windll.shell32.IsUserAnAdmin(), "O teste deve partir de processo administrativo."
    def auxiliar(args,exe=None):
        # Usa o mesmo motor que o auxiliar empacotado, com executável de teste conhecido.
        return [sys.executable,"-c",
                "import sys;from processo_restrito import _executar;sys.exit(_executar(sys.argv[1],sys.argv[2:]))",
                exe or sys._base_executable,*args]
    # Usa programas reais, não o redirecionador python.exe do venv, que cria
    # outro Job Object e exige console para repassar os sinais.
    cmd=str(Path(os.environ["SystemRoot"])/"System32"/"cmd.exe")
    r=subprocess.run(auxiliar(["/d","/c","echo native-ok"],cmd),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    assert r.returncode==0 and b"native-ok" in r.stdout,(r.returncode,r.stdout,r.stderr)
    from ferramentas import localizar
    ff=localizar("ff")
    assert ff,"FFmpeg de teste não disponível"
    r=subprocess.run(auxiliar(["-version"],str(ff)),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    assert r.returncode==0 and b"ffmpeg version" in r.stdout,(r.returncode,r.stdout,r.stderr)
    probe="""import ctypes,sys,winreg
assert not ctypes.windll.shell32.IsUserAnAdmin()
try:
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, "SOFTWARE", 0, winreg.KEY_SET_VALUE):
        raise AssertionError("Acesso administrativo de escrita permitido")
except PermissionError:
    pass
print('normal',flush=True)
print('stderr-ok',file=sys.stderr,flush=True)
sys.exit(7)
"""
    r=subprocess.run(auxiliar(["-c",probe]),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    assert r.returncode==7 and b"normal" in r.stdout and b"stderr-ok" in r.stderr,(r.returncode,r.stdout,r.stderr)
    with pasta_usuario_teste() as td:
        marcador=Path(td)/"filho.txt"
        script="import subprocess,sys,time,pathlib;p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(90)'],creationflags=subprocess.DETACHED_PROCESS);pathlib.Path(sys.argv[1]).write_text(str(p.pid));time.sleep(90)"
        with subprocess.Popen(auxiliar(["-c",script,str(marcador)]),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
            try:
                for _ in range(100):
                    if marcador.exists() or p.poll() is not None:break
                    time.sleep(.1)
                assert marcador.exists(),p.stderr.read() if p.poll() is not None else "Filho não iniciou."
                pid=int(marcador.read_text());assert psutil.pid_exists(pid)
                p.terminate();p.wait(timeout=10)
                for _ in range(50):
                    if not psutil.pid_exists(pid):break
                    time.sleep(.1)
                assert not psutil.pid_exists(pid),"Cancelamento deixou processo descendente."
            finally:
                if p.poll() is None:p.kill();p.wait(timeout=10)
    print("Processo restrito: token, saída e cancelamento nativos aprovados.",flush=True)


if __name__=="__main__":
    from testar_protecao_precisao import testar as testar_protecao
    testar_protecao()
    simulados()
    if "--somente-simulados" not in sys.argv:
        assert os.name=="nt","A validação nativa exige Windows."
        nativo_registro()
        nativo_processo()
