//! Protótipo de leitura de registros MFT por IOCTL documentado, sem acesso bruto
//! a setores. Não produz índice confiável nem autoriza acesso a arquivos.
use pyo3::prelude::*;
use pyo3::exceptions::PyValueError;
use std::{io, ptr};
use windows_sys::Win32::{Foundation::HANDLE, System::IO::DeviceIoControl};

const GET_RECORD: u32 = 0x00090068;
const ORDINAL: u64 = 0x0000_ffff_ffff_ffff;
pub(crate) type Metadata = (u64, u64, Vec<(u64, String)>);
type ResultRow = (u64, Option<Metadata>);

fn u16_at(b: &[u8], n: usize) -> Option<u16> {
    Some(u16::from_le_bytes(b.get(n..n+2)?.try_into().ok()?))
}
fn u32_at(b: &[u8], n: usize) -> Option<u32> {
    Some(u32::from_le_bytes(b.get(n..n+4)?.try_into().ok()?))
}
fn u64_at(b: &[u8], n: usize) -> Option<u64> {
    Some(u64::from_le_bytes(b.get(n..n+8)?.try_into().ok()?))
}

/// Valida identidade, fixups e atributos. Rejeita extensões e formatos
/// ambíguos em vez de estimar tamanho/data a partir de FILE_NAME.
fn parse_record(b: &mut [u8], reference: u64) -> Option<Metadata> {
    if b.get(..4)? != b"FILE" || u16_at(b,16)? as u64 != reference >> 48 {
        return None;
    }
    let flags = u16_at(b,22)?;
    if flags & 3 != 1 || u64_at(b,32)? != 0 { return None; }
    let usa = u16_at(b,4)? as usize;
    let count = u16_at(b,6)? as usize;
    if count < 2 || (count-1)*512 != b.len() || usa+count*2 > b.len() { return None; }
    let sequence = u16_at(b,usa)?;
    for i in 1..count {
        let end = i*512-2;
        let tail = u16_at(b,end)?;
        let restored = u16_at(b,usa+i*2)?;
        if tail != sequence && tail != restored { return None; }
        b[end..end+2].copy_from_slice(&restored.to_le_bytes());
    }
    let mut pos = u16_at(b,20)? as usize;
    let used = u32_at(b,24)? as usize;
    if pos < 42 || pos < usa+count*2 || used > b.len() || pos > used { return None; }
    let mut modified = None;
    let mut size = None;
    let mut names = Vec::new();
    loop {
        if pos+4 > used { return None; }
        let kind = u32_at(b,pos)?;
        if kind == 0xffff_ffff { break; }
        let len = u32_at(b,pos+4)? as usize;
        if len < 24 || len%8 != 0 || len > used-pos { return None; }
        let a = b.get(pos..pos+len)?;
        let nonresident = *a.get(8)?;
        let name_len = *a.get(9)? as usize;
        if kind == 0x20 || nonresident > 1 { return None; } // ATTRIBUTE_LIST
        if kind == 0x10 || kind == 0x30 || (kind == 0x80 && name_len == 0) {
            if nonresident == 0 {
                let start = u16_at(a,20)? as usize;
                let length = u32_at(a,16)? as usize;
                if start < 24 { return None; }
                let data = a.get(start..start.checked_add(length)?)?;
                match kind {
                    0x10 if modified.is_none() && data.len() >= 36 => {
                        if u32_at(data,32)? & (0x400|0x40) != 0 { return None; }
                        modified = Some(u64_at(data,8)?);
                    }
                    0x30 if data.len() >= 66 => {
                        let n = *data.get(64)? as usize;
                        let namespace = *data.get(65)?;
                        if namespace > 3 || n == 0 { return None; }
                        if namespace != 2 {
                            let chars: Vec<u16> = data.get(66..66+n*2)?.chunks_exact(2)
                                .map(|c| u16::from_le_bytes([c[0],c[1]])).collect();
                            let name = String::from_utf16(&chars).ok()?;
                            if name.contains(['\\','/',':','\0']) || name == "." || name == ".." {
                                return None;
                            }
                            names.push((u64_at(data,0)?, name));
                        }
                    }
                    0x80 if name_len == 0 && size.is_none() => size = Some(length as u64),
                    _ => return None,
                }
            } else if kind == 0x80 && name_len == 0 && size.is_none() && a.len() >= 64 && u64_at(a,16)? == 0 {
                size = Some(u64_at(a,48)?); // tamanho lógico, não alocação
            } else { return None; }
        }
        pos += len;
    }
    if names.is_empty() { return None; }
    Some((size?, modified?, names))
}

/// Consulta IDs em lotes limitados. O handle é emprestado de Volume (Python)
/// e deve ficar aberto durante a chamada; não o fechamos nem escrevemos nele.
#[pyfunction]
pub fn mft_read_batch(py: Python<'_>, handle: usize, record_size: usize, references: Vec<u64>) -> PyResult<Vec<ResultRow>> {
    if handle == 0 || handle == usize::MAX || !(512..=65536).contains(&record_size)
        || record_size%512 != 0 || references.len() > 4096 {
        return Err(PyValueError::new_err("Parâmetros MFT inválidos"));
    }
    Ok(py.allow_threads(move || -> io::Result<Vec<ResultRow>> {
        let mut buffer = vec![0u8;record_size+16];
        let mut results = Vec::with_capacity(references.len());
        for reference in references {
            let input = (reference & ORDINAL).to_le_bytes();
            let mut used = 0u32;
            // SAFETY: buffers vivos e dimensionados, chamada síncrona somente leitura.
            if unsafe { DeviceIoControl(handle as HANDLE,GET_RECORD,input.as_ptr().cast(),8,
                buffer.as_mut_ptr().cast(),buffer.len() as u32,&mut used,ptr::null_mut()) } == 0 {
                return Err(io::Error::last_os_error());
            }
            let used = used as usize;
            if used > buffer.len() || used < 12 { return Err(io::Error::other("Resposta MFT inválida")); }
            let output = &mut buffer[..used];
            let returned = u64_at(output,0).unwrap();
            let length = u32_at(output,8).unwrap() as usize;
            let result = if returned & ORDINAL == reference & ORDINAL
                && (returned >> 48 == 0 || returned >> 48 == reference >> 48)
                && length == record_size && length <= used-12 {
                parse_record(&mut output[12..12+length],reference)
            } else { None };
            results.push((reference,result));
        }
        Ok(results)
    })?)
}

/// Percorre a MFT em ordem decrescente, sem FSCTL_ENUM_USN_DATA intermediário.
/// Cada lote tem orçamento de cancelamento. Apenas metadados dos IDs conhecidos
/// pelo chamador saem da função; demais registros são analisados em memória.
#[pyfunction]
pub fn mft_walk_batch(py: Python<'_>, handle: usize, record_size: usize, cursor: u64,
                      limit: usize, references: Vec<u64>) -> PyResult<(Option<u64>, usize, usize, Vec<ResultRow>)> {
    if handle == 0 || handle == usize::MAX || !(512..=65536).contains(&record_size)
        || record_size%512 != 0 || cursor > ORDINAL || !(1..=8192).contains(&limit)
        || references.len()>100_000 {
        return Err(PyValueError::new_err("Parâmetros MFT inválidos"));
    }
    Ok(py.allow_threads(move || -> io::Result<_> {
        use std::collections::HashSet;
        let wanted: HashSet<u64> = references.into_iter().collect();
        let mut results = Vec::new();
        let mut parsed = 0;
        let (next,count)=walk_records(handle,record_size,cursor,limit,|reference,metadata| {
            if metadata.is_some() { parsed += 1; }
            if wanted.contains(&reference) { results.push((reference,metadata)); }
            Ok(())
        })?;
        Ok((next,count,parsed,results))
    })?)
}

/// Visitante nativo compartilha a leitura testada; não materializa a MFT no Python.
pub(crate) fn walk_records(handle:usize,record_size:usize,cursor:u64,limit:usize,
    mut visit:impl FnMut(u64,Option<Metadata>)->io::Result<()>)->io::Result<(Option<u64>,usize)> {
    if handle==0 || handle==usize::MAX || !(512..=65536).contains(&record_size)
        || record_size%512!=0 || cursor>ORDINAL || !(1..=8192).contains(&limit) {
        return Err(io::Error::other("Parâmetros MFT inválidos"));
    }
    let mut buffer=vec![0u8;record_size+16];
    let mut next=Some(cursor);
    let mut count=0;
    for _ in 0..limit {
        let Some(ordinal)=next else {break};
        let input=ordinal.to_le_bytes();
        let mut used=0u32;
        // SAFETY: IOCTL síncrono, buffers dimensionados, handle emprestado.
        if unsafe {DeviceIoControl(handle as HANDLE,GET_RECORD,input.as_ptr().cast(),8,
            buffer.as_mut_ptr().cast(),buffer.len() as u32,&mut used,ptr::null_mut())}==0 {
            return Err(io::Error::last_os_error());
        }
        let used=used as usize;
        if used>buffer.len() || used<12 {return Err(io::Error::other("Resposta MFT inválida"))}
        let output=&mut buffer[..used];
        let returned=u64_at(output,0).unwrap();
        let record=returned&ORDINAL;
        let length=u32_at(output,8).unwrap() as usize;
        if record>ordinal || length!=record_size || length>used-12 {
            return Err(io::Error::other("Cursor/registro MFT inválido"));
        }
        let body=&mut output[12..12+length];
        let seq=u16_at(body,16).ok_or_else(||io::Error::other("Sequência MFT ausente"))?;
        let reference=((seq as u64)<<48)|record;
        if returned>>48!=0 && returned>>48!=seq as u64 {
            return Err(io::Error::other("Identidade MFT divergente"));
        }
        visit(reference,parse_record(body,reference))?;
        count+=1;
        next=record.checked_sub(1);
    }
    Ok((next,count))
}
