"""Verifica a alocação inicial de entradas FAT/exFAT em leitura bruta.

A numeração de entradas segue o TSK 4.15 (FATFS_FIRST_NORMINO=3).
A consulta de bitmap usa a API nativa do Windows; não abre arquivos ativos.
"""
import ctypes as c
from ctypes import wintypes as w
import struct
from functools import lru_cache


class AlocacaoFAT:
    """Mantém um único handle de leitura durante a busca em uma unidade FAT."""

    def __init__(self, origem):
        self.origem = origem
        self.k = k = c.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
        k.CreateFileW.restype = w.HANDLE
        k.CloseHandle.argtypes = [w.HANDLE]
        k.SetFilePointerEx.argtypes = [w.HANDLE, c.c_longlong, c.c_void_p, w.DWORD]
        k.SetFilePointerEx.restype = w.BOOL
        k.ReadFile.argtypes = [w.HANDLE, c.c_void_p, w.DWORD, c.POINTER(w.DWORD), c.c_void_p]
        k.ReadFile.restype = w.BOOL
        k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.POINTER(w.DWORD), c.c_void_p]
        k.DeviceIoControl.restype = w.BOOL
        self.h = k.CreateFileW(origem.dispositivo, 0x80000000, 7, None, 3, 0, None)
        if self.h in (None, c.c_void_p(-1).value):
            raise OSError(c.get_last_error(), "Não foi possível consultar alocação FAT.")
        try:
            b = self.ler(0, 4096)
            if origem.sistema == "FAT32":
                self.setor = struct.unpack_from("<H", b, 11)[0]
                self.spc = b[13]
                reservados = struct.unpack_from("<H", b, 14)[0]
                fats = b[16]
                fatlen = struct.unpack_from("<I", b, 36)[0]
                self.inicio = reservados + fats * fatlen
                self.clusters = (struct.unpack_from("<I", b, 32)[0]-self.inicio)//max(1,self.spc)
            else:
                if b[3:11] != b"EXFAT   " or not 9 <= b[108] <= 12 or b[109] > 25-b[108]:
                    raise RuntimeError("Cabeçalho exFAT inválido.")
                self.setor, self.spc = 1 << b[108], 1 << b[109]
                self.inicio, self.clusters = struct.unpack_from("<II", b, 88)
            if (self.setor not in (512, 1024, 2048, 4096) or not self.spc or self.spc & (self.spc-1)
                    or self.inicio <= 0 or self.clusters <= 0
                    or (self.inicio+self.clusters*self.spc)*self.setor > origem.tamanho):
                raise RuntimeError("Geometria FAT inválida.")
            self.cache = lru_cache(maxsize=512)(self.ler_setor)
            self.bitmap = None
        except BaseException:
            self.close()
            raise

    def close(self):
        """Libera o handle e o cache de setores, sem operações de escrita."""
        if getattr(self, "cache", None):
            self.cache.cache_clear()
        if self.h not in (None, c.c_void_p(-1).value):
            self.k.CloseHandle(self.h)
            self.h = None

    def ler(self, pos, tamanho):
        """Lê somente regiões alinhadas ao setor e dentro da unidade."""
        if pos < 0 or pos+tamanho > self.origem.tamanho:
            raise RuntimeError("Endereço FAT fora da unidade.")
        d, n = c.create_string_buffer(tamanho), w.DWORD()
        if not self.k.SetFilePointerEx(self.h, pos, None, 0) or not self.k.ReadFile(self.h, d, tamanho, c.byref(n), None) or n.value != tamanho:
            raise OSError(c.get_last_error(), "Leitura FAT incompleta.")
        return d.raw

    def ler_setor(self, numero):
        """Lê um setor de metadados; o cache evita I/O repetida."""
        return self.ler(numero*self.setor, self.setor)

    def livre(self, cluster):
        """Verifica bitmap nativo, inclusive quando a resposta é parcial."""
        lcn = cluster-2
        if not 0 <= lcn < self.clusters:
            return False
        if self.bitmap is None or not self.bitmap[0] <= lcn < self.bitmap[0]+len(self.bitmap[1])*8:
            origem = c.create_string_buffer(struct.pack("<q", lcn))
            saida, n = c.create_string_buffer(65536), w.DWORD()
            ok = self.k.DeviceIoControl(self.h, 0x9006F, origem, 8, saida, len(saida), c.byref(n), None)
            if not ok and c.get_last_error() != 234:
                raise OSError(c.get_last_error(), "Bitmap de alocação FAT indisponível.")
            if n.value <= 16:
                raise RuntimeError("Bitmap de alocação incompleto.")
            inicio, total = struct.unpack_from("<qq", saida.raw)
            bits = saida.raw[16:n.value]
            if not inicio <= lcn < inicio + min(total, len(bits)*8):
                raise RuntimeError("Bitmap de alocação inconsistente.")
            self.bitmap = inicio, bits
        inicio, bits = self.bitmap
        indice = lcn-inicio
        return not bits[indice//8] & (1 << (indice%8))

    def confirmar(self, r):
        """Confere a entrada primária excluída, tamanho e cluster original livre."""
        indice = int(r.inode)-3
        if indice < 0:
            return False
        setor, off = divmod(indice*32, self.setor)
        setor += self.inicio
        if setor >= self.inicio+self.clusters*self.spc:
            return False
        entrada = self.cache(setor)[off:off+32]
        if self.origem.sistema == "FAT32":
            if entrada[0] != 0xe5 or entrada[11] & 0x18 or struct.unpack_from("<I", entrada, 28)[0] != r.tamanho:
                return False
            cluster = (struct.unpack_from("<H", entrada, 20)[0] << 16) | struct.unpack_from("<H", entrada, 26)[0]
            cluster &= 0x0fffffff
        else:
            if entrada[0] != 0x05:
                return False
            # A extensão de fluxo deve estar no mesmo cluster físico da entrada.
            # Não segue uma extensão fragmentada não validada.
            if off+32 == self.setor:
                if (setor-self.inicio+1) % self.spc == 0:
                    return False
                fluxo = self.cache(setor+1)[:32]
            else:
                fluxo = self.cache(setor)[off+32:off+64]
            if fluxo[0] != 0x40 or struct.unpack_from("<Q", fluxo, 24)[0] != r.tamanho:
                return False
            cluster = struct.unpack_from("<I", fluxo, 20)[0]
        return self.livre(cluster) if r.tamanho else cluster == 0
