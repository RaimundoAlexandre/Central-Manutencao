//! Enumeração de diretórios em lotes maiores pela API documentada do Windows.
use std::ffi::{OsStr, OsString};
use std::io;
use std::os::windows::ffi::{OsStrExt, OsStringExt};
use std::path::{Path, Prefix, Component};
use std::ptr;
use windows_sys::Win32::Foundation::{HANDLE, INVALID_HANDLE_VALUE, ERROR_FILE_NOT_FOUND, ERROR_NO_MORE_FILES, ERROR_INVALID_PARAMETER};
use windows_sys::Win32::Storage::FileSystem::{
    FindFirstFileExW, FindNextFileW, FindClose, WIN32_FIND_DATAW,
    FindExInfoBasic, FindExSearchNameMatch, FIND_FIRST_EX_LARGE_FETCH,
    FILE_ATTRIBUTE_DIRECTORY, FILE_ATTRIBUTE_REPARSE_POINT, FILE_ATTRIBUTE_DEVICE,
};

pub struct Entry {
    pub name: OsString,
    pub directory: bool,
    pub regular: bool,
    pub modified: f64,
    pub size: u64,
}

/// O handle é fechado pelo RAII, mesmo em cancelamento. Guardado como inteiro
/// para permitir que toda a operação seja executada sem o GIL.
pub struct Directory {
    handle: usize,
    first: Option<WIN32_FIND_DATAW>,
    finished: bool,
}

fn pattern(path: &Path) -> io::Result<Vec<u16>> {
    // Prefixo verbatim preserva caminhos longos sem mudar o caminho exibido no índice.
    let mut w: Vec<u16> = match path.components().next() {
        Some(Component::Prefix(p)) if matches!(p.kind(), Prefix::Disk(_)) && path.is_absolute() => {
            let mut v: Vec<u16> = OsStr::new(r"\\?\").encode_wide().collect();
            v.extend(path.as_os_str().encode_wide());
            v
        }
        Some(Component::Prefix(p)) if matches!(p.kind(), Prefix::VerbatimDisk(_)) && path.is_absolute() =>
            path.as_os_str().encode_wide().collect(),
        _ => return Err(io::Error::new(io::ErrorKind::InvalidInput, "Unidade local absoluta necessária")),
    };
    if w.contains(&0) { return Err(io::Error::new(io::ErrorKind::InvalidInput, "Caminho com NUL")); }
    if w.last() != Some(&92) { w.push(92); }
    w.extend([42, 0]);
    Ok(w)
}

impl Directory {
    pub fn open(path: &Path) -> io::Result<Self> {
        let wide = pattern(path)?;
        // A estrutura ABI é fornecida por windows-sys. O Win32 preenche a saída.
        let mut data: WIN32_FIND_DATAW = unsafe { std::mem::zeroed() };
        // SAFETY: UTF-16 terminado em NUL; buffer válido e parâmetros Win32 documentados.
        let mut handle = unsafe { FindFirstFileExW(wide.as_ptr(), FindExInfoBasic,
            (&mut data as *mut WIN32_FIND_DATAW).cast(), FindExSearchNameMatch,
            ptr::null_mut(), FIND_FIRST_EX_LARGE_FETCH) };
        if handle == INVALID_HANDLE_VALUE {
            let error = io::Error::last_os_error();
            if error.raw_os_error() == Some(ERROR_INVALID_PARAMETER as i32) {
                // Alguns drivers/sistemas de arquivos podem não aceitar o buffer grande.
                handle = unsafe { FindFirstFileExW(wide.as_ptr(), FindExInfoBasic,
                    (&mut data as *mut WIN32_FIND_DATAW).cast(), FindExSearchNameMatch,
                    ptr::null_mut(), 0) };
            }
            if handle == INVALID_HANDLE_VALUE {
                let e=io::Error::last_os_error();
                if e.raw_os_error()==Some(ERROR_FILE_NOT_FOUND as i32) && path.is_dir() {
                    return Ok(Self {handle:0,first:None,finished:true});
                }
                return Err(e);
            }
        }
        Ok(Self {handle:handle as usize,first:Some(data),finished:false})
    }

    fn next_data(&mut self) -> Option<io::Result<WIN32_FIND_DATAW>> {
        if self.finished { return None; }
        if let Some(d)=self.first.take() { return Some(Ok(d)); }
        let mut data: WIN32_FIND_DATAW=unsafe {std::mem::zeroed()};
        // SAFETY: handle exclusivo de enumeração aberto; buffer de saída adequado.
        if unsafe {FindNextFileW(self.handle as HANDLE,&mut data)} != 0 {
            return Some(Ok(data));
        }
        self.finished=true;
        let e=io::Error::last_os_error();
        if e.raw_os_error()==Some(ERROR_NO_MORE_FILES as i32) {None} else {Some(Err(e))}
    }
}

impl Iterator for Directory {
    type Item=io::Result<Entry>;
    fn next(&mut self) -> Option<Self::Item> {
        let data=match self.next_data()? {Ok(d)=>d,Err(e)=>return Some(Err(e))};
        let len=data.cFileName.iter().position(|&x|x==0).unwrap_or(data.cFileName.len());
        let name=&data.cFileName[..len];
        let attrs=data.dwFileAttributes;
        // Cada entrada, inclusive excluídos, conta no orçamento de cancelamento.
        if name==[46] || name==[46,46] || attrs & (FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DEVICE) != 0 {
            return Some(Ok(Entry{name:OsString::new(),directory:false,regular:false,modified:0.0,size:0}));
        }
        let directory=attrs & FILE_ATTRIBUTE_DIRECTORY != 0;
        let ticks=((data.ftLastWriteTime.dwHighDateTime as u64)<<32)|data.ftLastWriteTime.dwLowDateTime as u64;
        let modified=((ticks as i128 - 116_444_736_000_000_000i128) as f64)/10_000_000.0;
        let size=((data.nFileSizeHigh as u64)<<32)|data.nFileSizeLow as u64;
        Some(Ok(Entry{name:OsString::from_wide(name),directory,regular:!directory,modified,size}))
    }
}

impl Drop for Directory {
    fn drop(&mut self) {
        if self.handle!=0 {
            // SAFETY: este objeto possui o handle e o libera exatamente uma vez.
            unsafe {FindClose(self.handle as HANDLE)};
        }
    }
}
