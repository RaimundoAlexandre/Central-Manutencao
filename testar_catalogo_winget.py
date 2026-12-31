"""Testes sem rede ou WinGet real, incluindo catálogo sintético grande."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from catalogo_winget import Modelo, interpretar, consultar, largura, PAGINA


def tabela(rows):
    def celula(texto, w):
        return texto+" "*max(0,w-sum(map(largura,texto)))
    return "\n".join([celula("Nome",32)+celula("Id",35)+celula("Versão",15)+"Fonte",
                     "-"*92]+[celula(n,32)+celula(k,35)+celula(v,15)+"winget" for n,k,v in rows])


def testar():
    dados = [("Editor Ágil","Teste.Editor","1.0"),("日本語","Teste.Japon","2.0"),
             ("Duplicado","teste.editor","2.0"),("Truncado","Teste.ID...","1.0"),
             ("Truncado","Teste.ID…","1.0"),("Inválido","Teste. x","1.0")]
    rows, ignorados = interpretar(tabela(dados))
    assert rows == tuple(dados[:2]) and ignorados == 3, (rows, ignorados)
    try:
        interpretar("Erro de conexão")
    except ValueError:
        pass
    else:
        raise AssertionError("Saída inválida aceita")
    curados = [("Utilitários","Editor","Teste.Editor","Teste.Editor")]
    m = Modelo(curados,rows)
    assert len(m.rows)==2 and len(m.filtrar("japon"))==1
    assert len(m.filtrar("editor","Utilitários"))==1
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"cache.json"
        def falha():
            raise RuntimeError("indisponível")
        r = consultar(path,lambda:tabela(dados))
        assert r.origem=="WinGet" and path.is_file()
        assert consultar(path,falha).origem=="Cache"
        assert consultar(path,falha,True).aviso
        assert consultar(path,lambda:tabela(dados[:1]),True).aviso
        path.write_text("corrompido")
        try:
            consultar(path,falha)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Cache inválido aceito")
    grandes=tuple((f"Programa {i}",f"Vendor.App{i}","1.0") for i in range(20_000))
    saida=tabela(grandes)
    t=perf_counter();registros,_=interpretar(saida);m=Modelo(curados,registros)
    construir=perf_counter()-t
    t=perf_counter();resultado=m.filtrar("vendor.app19999");busca=perf_counter()-t
    assert len(m.rows)==20_001 and len(resultado)==1
    assert len(m.pagina(m.rows,0)[0])==PAGINA
    assert len(m.pagina(m.rows,10000)[0])==1
    print(f"Catálogo: 20.000 pacotes simulados; leitura e modelo {construir:.3f}s; busca {busca*1000:.2f}ms.")


if __name__=="__main__":
    testar()
