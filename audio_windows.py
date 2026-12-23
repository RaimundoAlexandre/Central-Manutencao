"""Core Audio MMDevice: leitura e controle de volume por endpoint, sem gravação.
A seleção de dispositivo padrão permanece na interface oficial do Windows.
"""
import ctypes as C
import os
import uuid
from contextlib import contextmanager

P=C.c_void_p
U=C.c_uint32
L=C.c_long
F=C.c_float
W=C.c_wchar_p

class GUID(C.Structure):
    _fields_=[("data",C.c_ubyte*16)]
    def __init__(self,s):super().__init__((C.c_ubyte*16).from_buffer_copy(uuid.UUID(s).bytes_le))

class Key(C.Structure):
    _fields_=[("fmtid",GUID),("pid",U)]

class Variant(C.Structure):
    _fields_=[("vt",C.c_ushort),("reserved",C.c_ushort*3),("data",P*2)]

def call(obj,index,restype,*args):
    """Método COM por vtable, com assinatura explícita do SDK Windows."""
    return C.WINFUNCTYPE(restype,P,*args)(C.cast(obj,C.POINTER(C.POINTER(P))).contents[index])

def check(hr):
    if hr<0:raise OSError(f"Core Audio HRESULT 0x{hr & 0xffffffff:08X}")

def invoke(obj,index,types,*args):
    check(call(obj,index,L,*types)(obj,*args))

def release(obj):
    if obj:call(obj,2,U)(obj)

@contextmanager
def enumerador():
    """Cada worker mantém sua própria sessão COM e libera referências."""
    if os.name!="nt":raise OSError("Core Audio requer Windows.")
    api=C.WinDLL("ole32",use_last_error=True)
    api.CoInitializeEx.argtypes=[P,U];api.CoInitializeEx.restype=L
    api.CoCreateInstance.argtypes=[C.POINTER(GUID),P,U,C.POINTER(GUID),C.POINTER(P)];api.CoCreateInstance.restype=L
    hr=api.CoInitializeEx(None,0);check(hr)
    e=P()
    try:
        check(api.CoCreateInstance(C.byref(GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")),None,1,C.byref(GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")),C.byref(e)))
        yield e,api
    finally:release(e);api.CoUninitialize()

def identidade(d,api):
    ptr=P()
    try:
        invoke(d,5,[C.POINTER(P)],C.byref(ptr))
        return C.wstring_at(ptr)
    finally:
        api.CoTaskMemFree.argtypes=[P];api.CoTaskMemFree(ptr)

def nome(d,api):
    store=P();v=Variant()
    try:
        invoke(d,4,[U,C.POINTER(P)],0,C.byref(store))
        k=Key(GUID("A45C254E-DF1C-4EFD-8020-67D146A850E0"),14)
        invoke(store,5,[C.POINTER(Key),C.POINTER(Variant)],C.byref(k),C.byref(v))
        return C.wstring_at(v.data[0]) if v.vt==31 and v.data[0] else "Dispositivo sem nome"
    finally:
        api.PropVariantClear.argtypes=[C.POINTER(Variant)];api.PropVariantClear(C.byref(v));release(store)

@contextmanager
def interface(d,iid):
    p=P()
    try:
        invoke(d,3,[C.POINTER(GUID),U,P,C.POINTER(P)],C.byref(GUID(iid)),23,None,C.byref(p))
        yield p
    finally:release(p)

VOLUME="5CDF2C82-841E-4546-9722-0CF74078229A"
METER="C02216F6-8C67-4B5B-9D00-D008E73E0064"

def controles(d):
    with interface(d,VOLUME) as v:
        nivel=F();mudo=C.c_int()
        invoke(v,9,[C.POINTER(F)],C.byref(nivel));invoke(v,15,[C.POINTER(C.c_int)],C.byref(mudo))
        return round(nivel.value*100),bool(mudo.value)

def consultar():
    """Enumera saídas e entradas, inclusive desligadas, com padrão multimídia."""
    rows=[]
    with enumerador() as (e,api):
        for fluxo in (0,1):
            padrao=None;p=P()
            try:
                invoke(e,4,[C.c_int,C.c_int,C.POINTER(P)],fluxo,1,C.byref(p));padrao=identidade(p,api)
            except OSError:pass
            finally:release(p)
            col=P()
            try:
                invoke(e,3,[C.c_int,U,C.POINTER(P)],fluxo,15,C.byref(col))
                n=U();invoke(col,3,[C.POINTER(U)],C.byref(n))
                for i in range(min(n.value,512)):
                    d=P()
                    try:
                        invoke(col,4,[U,C.POINTER(P)],i,C.byref(d));ident=identidade(d,api);st=U();invoke(d,6,[C.POINTER(U)],C.byref(st))
                        try:titulo=nome(d,api)
                        except OSError:titulo="Dispositivo sem nome"
                        vol=mudo=None
                        if st.value==1:
                            try:vol,mudo=controles(d)
                            except OSError:pass
                        rows.append(dict(id=ident,nome=titulo,fluxo=fluxo,estado=st.value,padrao=ident==padrao,volume=vol,mudo=mudo))
                    finally:release(d)
            finally:release(col)
    return rows

@contextmanager
def endpoint(ident):
    with enumerador() as (e,api):
        d=P()
        try:
            invoke(e,5,[W,C.POINTER(P)],ident,C.byref(d));st=U();invoke(d,6,[C.POINTER(U)],C.byref(st))
            if st.value!=1:raise OSError("Dispositivo não está ativo.")
            yield d
        finally:release(d)

def alterar(ident,volume,mudo):
    """Altera somente o endpoint escolhido; controles devem ser revisados pelo usuário."""
    if type(volume) is not int or not 0<=volume<=100 or type(mudo) is not bool:raise ValueError("Volume inválido.")
    with endpoint(ident) as d,interface(d,VOLUME) as v:
        invoke(v,7,[F,P],volume/100,None);invoke(v,14,[C.c_int,P],int(mudo),None)
    return consultar()

def pico(ident):
    """Amostra de pico; não captura nem guarda áudio."""
    with endpoint(ident) as d,interface(d,METER) as m:
        p=F();invoke(m,3,[C.POINTER(F)],C.byref(p));return max(0,min(100,round(p.value*100)))
