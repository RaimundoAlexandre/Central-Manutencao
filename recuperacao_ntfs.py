"""Leitura sequencial da MFT NTFS 3.x, sem escrita nem varredura de conteúdo.

O fluxo bruto da MFT é fornecido pelo motor existente. Apenas registros base
livres são candidatos; diretórios alocados servem exclusivamente para localizar
o caminho, validando o número de sequência da referência de cada pai.
"""
import struct

MAX_METADADOS = 1_000_000
MASCARA = (1 << 48) - 1


def u16(d, o):
    """Inteiro NTFS little-endian de 16 bits."""
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    """Inteiro NTFS little-endian de 32 bits."""
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    """Inteiro NTFS little-endian de 64 bits."""
    return struct.unpack_from("<Q", d, o)[0]


def nome_valido(nome):
    """Recusa componentes que possam apontar para outro caminho ou fluxo."""
    return bool(nome and nome not in (".", "..") and not nome.endswith((" ", "."))
                and not any(c in '<>:"/\\|?*' or ord(c) < 32 for c in nome))


def interpretar_mft(bruto):
    """Valida fixups e limites; retorna somente atributos base úteis."""
    if len(bruto) < 512 or bruto[:4] != b"FILE":
        return None
    d = bytearray(bruto)
    off, n = u16(d, 4), u16(d, 6)
    if n < 2 or off < 8 or off + n * 2 > len(d) or len(d) % (n - 1):
        return None
    passo = len(d) // (n - 1)
    if passo < 512 or passo & (passo - 1):
        return None
    for i in range(1, n):
        fim = i * passo - 2
        if d[fim:fim+2] != d[off:off+2]:
            return None
        d[fim:fim+2] = d[off+2*i:off+2*i+2]
    seq, a, flags = u16(d, 16), u16(d, 20), u16(d, 22)
    usado = u32(d, 24)
    if not seq or flags & ~3 or u64(d, 32) or not 48 <= a <= usado <= len(d):
        return None
    ativo, diretorio = bool(flags & 1), bool(flags & 2)
    if ativo and not diretorio:
        return None  # Nem interpreta atributos dos arquivos existentes.
    nomes, dados = [], []
    lista = False
    while a + 4 <= usado:
        tipo = u32(d, a)
        if tipo == 0xffffffff:
            break
        if a + 24 > usado:
            return None
        tam = u32(d, a+4)
        nao_res, nome_len = d[a+8:a+10]
        if nao_res not in (0, 1) or tam < (64 if nao_res else 24) or a + tam > usado or tam % 8:
            return None
        if tipo == 0x20:
            lista = True  # Atributos distribuídos: não promete extração completa.
        if tipo == 0x30 and not nao_res and not nome_len:
            t, o = u32(d, a+16), u16(d, a+20)
            if o < 24 or t < 66 or o+t > tam:
                return None
            v = d[a+o:a+o+t]
            nl, ns = v[64:66]
            if ns in (0, 1, 3) and 66+2*nl <= len(v):
                try:
                    nome = v[66:66+2*nl].decode("utf-16-le")
                except UnicodeError:
                    nome = ""
                if nome_valido(nome):
                    ref = u64(v, 0)
                    data = max(0, (u64(v, 16) - 116444736000000000)//10_000_000)
                    # Flag de reparse: não segue junções nem nomes de links duvidosos.
                    if not u32(v, 56) & 0x400:
                        nomes.append((ref & MASCARA, ref >> 48, nome, data))
        if tipo == 0x80 and not nome_len and not diretorio:
            if nao_res:
                if u64(d, a+16) != 0:
                    lista = True
                else:
                    dados.append((u16(d, a+14), u64(d, a+48), u16(d, a+12)))
            else:
                t, o = u32(d, a+16), u16(d, a+20)
                if o < 24 or o+t > tam:
                    return None
                dados.append((u16(d, a+14), t, u16(d, a+12)))
        a += tam
    else:
        return None
    return seq, ativo, diretorio, nomes, dados, lista


def ler_mft(saida, cancelar):
    """Lê blocos FILE em ordem; não pesquisa setores de conteúdo dos usuários."""
    inicial = saida.read(512)
    if len(inicial) != 512 or inicial[:4] != b"FILE":
        raise RuntimeError("Não foi possível identificar a MFT.")
    tamanho = u32(inicial, 28)
    if not 512 <= tamanho <= 65536 or tamanho & (tamanho-1):
        raise RuntimeError("Tamanho do registro NTFS não reconhecido.")
    primeiro = inicial + saida.read(tamanho-512)
    if len(primeiro) != tamanho or not interpretar_cabecalho(primeiro):
        raise RuntimeError("Cabeçalho da MFT inválido.")
    dirs, livres = {}, []
    i = 0
    bruto = primeiro
    while bruto:
        if cancelar.is_set():
            raise InterruptedError("Operação cancelada.")
        if len(bruto) != tamanho:
            raise RuntimeError("Leitura incompleta da MFT.")
        r = interpretar_mft(bruto)
        if r:
            seq, ativo, dir_, nomes, dados, lista = r
            if ativo and dir_:
                dirs[(i, seq)] = nomes
            elif not ativo and not dir_ and i >= 24 and nomes:
                livres.append((i, seq, nomes, dados, lista))
            if len(dirs) + len(livres) > MAX_METADADOS:
                raise RuntimeError("Limite de metadados atingido; busca interrompida sem resultados enganosos.")
        i += 1
        bruto = saida.read(tamanho)
    return dirs, livres


def interpretar_cabecalho(d):
    """Confirma que o primeiro registro é a MFT base, alocada."""
    return d[:4] == b"FILE" and u16(d, 22) & 1 and not u64(d, 32)


def caminho_pai(dirs, chave, cache, visitados=None):
    """Resolve ancestrais por número E sequência; não atribui caminhos obsoletos."""
    if chave in cache:
        return cache[chave]
    if chave not in dirs:
        return None
    if chave[0] == 5:
        return ""
    visitados = set() if visitados is None else visitados
    if chave in visitados or len(visitados) >= 128:
        return None
    visitados.add(chave)
    caminhos = set()
    for pai, seq, nome, _ in dirs[chave]:
        prefixo = caminho_pai(dirs, (pai, seq), cache, visitados)
        if prefixo is not None:
            caminhos.add(prefixo + "/" + nome)
    visitados.remove(chave)
    resultado = next(iter(caminhos)) if len(caminhos) == 1 else None
    cache[chave] = resultado
    return resultado
