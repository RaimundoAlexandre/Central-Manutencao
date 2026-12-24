//! Candidato MFT híbrido. Somente nomes enumerados por um handle de diretório
//! acessível seguem para o SQLite; a MFT não concede acesso a nenhum caminho.
use crate::mft::{walk_records, Metadata};
use pyo3::prelude::*;
use std::{collections::HashMap, fs::OpenOptions, io, path::{Path, PathBuf}};
use std::os::windows::{fs::OpenOptionsExt, io::AsRawHandle};
use windows_sys::Win32::{
    Foundation::{HANDLE, ERROR_NO_MORE_FILES, ERROR_ACCESS_DENIED, ERROR_FILE_NOT_FOUND, ERROR_PATH_NOT_FOUND},
    Storage::FileSystem::{GetFileInformationByHandle, GetFileInformationByHandleEx,
        BY_HANDLE_FILE_INFORMATION, FILE_ID_BOTH_DIR_INFO, FileIdBothDirectoryInfo,
        FILE_ATTRIBUTE_DIRECTORY, FILE_ATTRIBUTE_REPARSE_POINT, FILE_ATTRIBUTE_DEVICE},
};

type Row = (String, String, u64, f64);
type Batch = (Vec<Row>, Vec<(String,String)>, usize, bool);
type Candidates = HashMap<String, (u64,u64,u64)>; // nome -> FRN, tamanho, FILETIME
const MAX_NAMES: usize = 2_000_000;
const MAX_NAME_BYTES: usize = 160 * 1024 * 1024;
const BUFFER_WORDS: usize = 8192;

/// Lê listas de diretórios por blocos alinhados, em vez de chamar FindNextFile
/// para cada entrada. O handle não segue reparse points e exige LIST_DIRECTORY.
struct Directory {
    file: std::fs::File,
    reference: u64,
    buffer: Vec<u64>,
    offset: Option<usize>,
    finished: bool,
}

struct Entry { name: String, reference: u64, attrs: u32, size: u64, ticks: u64 }

impl Directory {
    /// Reutiliza o buffer do trabalhador após abertura válida do diretório.
    fn open(path: &Path, buffer: &mut Vec<u64>) -> io::Result<Self> {
        let file = OpenOptions::new().access_mode(1 | 0x80).share_mode(7)
            .custom_flags(0x02000000 | 0x00200000).open(path)?;
        let mut info: BY_HANDLE_FILE_INFORMATION = unsafe {std::mem::zeroed()};
        if unsafe {GetFileInformationByHandle(file.as_raw_handle() as HANDLE,&mut info)} == 0 {
            return Err(io::Error::last_os_error());
        }
        if info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY == 0
            || info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(io::Error::new(io::ErrorKind::PermissionDenied,"Diretório redirecionado ou alterado"));
        }
        let reference = ((info.nFileIndexHigh as u64)<<32) | info.nFileIndexLow as u64;
        Ok(Self {file,reference,buffer:std::mem::take(buffer),offset:None,finished:false})
    }

    fn next(&mut self) -> io::Result<Option<Entry>> {
        if self.finished {return Ok(None)}
        if self.offset.is_none() {
            self.buffer.fill(0);
            // SAFETY: buffer alinhado a 8 bytes, handle próprio, chamada síncrona.
            if unsafe {GetFileInformationByHandleEx(self.file.as_raw_handle() as HANDLE,
                FileIdBothDirectoryInfo,self.buffer.as_mut_ptr().cast(),(self.buffer.len()*8) as u32)} == 0 {
                let e=io::Error::last_os_error();
                if e.raw_os_error()==Some(ERROR_NO_MORE_FILES as i32) {
                    self.finished=true;return Ok(None);
                }
                return Err(e);
            }
            self.offset=Some(0);
        }
        let pos=self.offset.unwrap();
        // ABI fornecida por windows-sys, offsets calculados pelo compilador.
        let header=std::mem::offset_of!(FILE_ID_BOTH_DIR_INFO, FileName);
        let bytes=unsafe {std::slice::from_raw_parts(self.buffer.as_ptr().cast::<u8>(),self.buffer.len()*8)};
        let bad=||io::Error::new(io::ErrorKind::InvalidData,"Registro de diretório inválido");
        let field=|n:usize,len:usize| bytes.get(pos+n..pos+n+len).ok_or_else(bad);
        let read32=|n| -> io::Result<u32> {Ok(u32::from_le_bytes(field(n,4)?.try_into().unwrap()))};
        let read64=|n| -> io::Result<u64> {Ok(u64::from_le_bytes(field(n,8)?.try_into().unwrap()))};
        if pos%8!=0 || pos+header>bytes.len() {return Err(bad())}
        let next=read32(0)? as usize;
        let n=read32(std::mem::offset_of!(FILE_ID_BOTH_DIR_INFO, FileNameLength))? as usize;
        let end=if next==0 {bytes.len()} else {
            if next%8!=0 || next<header || pos+next>=bytes.len() {return Err(bad())}
            pos+next
        };
        if n==0 || n%2!=0 || n>end-pos-header {return Err(bad())}
        let chars:Vec<u16>=field(header,n)?.chunks_exact(2)
            .map(|x|u16::from_le_bytes([x[0],x[1]])).collect();
        let name=String::from_utf16(&chars).map_err(|_|bad())?;
        if name.contains(['\\','/',':','\0']) {return Err(bad())}
        let attrs=read32(std::mem::offset_of!(FILE_ID_BOTH_DIR_INFO, FileAttributes))?;
        let reference=read64(std::mem::offset_of!(FILE_ID_BOTH_DIR_INFO, FileId))?;
        let size=read64(std::mem::offset_of!(FILE_ID_BOTH_DIR_INFO, EndOfFile))?;
        let ticks=read64(std::mem::offset_of!(FILE_ID_BOTH_DIR_INFO, LastWriteTime))?;
        self.offset=if next==0 {None} else {Some(pos+next)};
        Ok(Some(Entry{name,reference,attrs,size,ticks}))
    }
}

#[pyclass]
pub struct MftScanner {
    root: PathBuf,
    pending: Vec<PathBuf>,
    active: Option<(PathBuf,Directory,Candidates)>,
    buffer: Vec<u64>,
    offered: Vec<PathBuf>,
    catalog: HashMap<u64,Candidates>,
    names: usize,
    name_bytes: usize,
    matched: usize,
    fallback: usize,
    prepared: bool,
    batch_only: bool,
    expected_cursor: Option<u64>,
}

impl MftScanner {
    /// Usa MFT somente quando nome, FRN completo e metadados coincidem com
    /// a enumeração acessível; entradas ausentes/ambíguas recebem metadados vivos.
    fn scan(&mut self,limit:usize)->io::Result<Batch> {
        let mut files=Vec::new();
        let mut dirs=Vec::new();
        let mut skipped=0;
        if !self.prepared || !self.offered.is_empty() {return Err(io::Error::other("Scanner ainda não autorizado"))}
        for _ in 0..limit {
            if self.active.is_none() {
                let Some(path)=self.pending.pop() else {return Ok((files,dirs,skipped,self.offered.is_empty()))};
                match Directory::open(&path, &mut self.buffer) {
                    Ok(dir)=>{
                        let candidates=self.catalog.remove(&dir.reference).unwrap_or_default();
                        self.active=Some((path,dir,candidates));
                    },
                    Err(e) if path!=self.root && (e.kind()==io::ErrorKind::PermissionDenied ||
                        matches!(e.raw_os_error(),Some(x) if x==ERROR_ACCESS_DENIED as i32 || x==ERROR_FILE_NOT_FOUND as i32 || x==ERROR_PATH_NOT_FOUND as i32)) => {
                        // Se o motor convencional consegue abrir, a falha é
                        // particular do verificador; reiniciar pelo motor seguro.
                        if crate::win32::Directory::open(&path).is_ok() {return Err(e)}
                        skipped+=1;continue
                    },
                    Err(e)=>return Err(e),
                }
            }
            let (folder,dir,candidates)=self.active.as_mut().unwrap();
            let Some(entry)=dir.next()? else {
                // Recupera a alocação de 64 KiB para o próximo diretório.
                if let Some((_, finished, _)) = self.active.take() {
                    self.buffer = finished.buffer;
                }
                continue
            };
            if entry.name=="." || entry.name==".." || entry.attrs&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DEVICE)!=0 {continue}
            let path=folder.join(&entry.name);
            let text=path.to_str().ok_or_else(||io::Error::other("Caminho não representável"))?.to_owned();
            if entry.attrs&FILE_ATTRIBUTE_DIRECTORY!=0 {
                self.offered.push(path);dirs.push((entry.name,text));continue
            }
            let (size,ticks)=match candidates.remove(&entry.name) {
                Some((reference,size,ticks)) if (reference,size,ticks)==(entry.reference,entry.size,entry.ticks) => {
                    self.matched+=1;(size,ticks)
                }
                _=>{self.fallback+=1;(entry.size,entry.ticks)}
            };
            let modified=((ticks as i128-116_444_736_000_000_000i128) as f64)/10_000_000.0;
            files.push((entry.name,text,size,modified));
        }
        Ok((files,dirs,skipped,false))
    }
}

#[pymethods]
impl MftScanner {
    #[new]
    fn new(root:String, batch_only:bool)->Self {
        let root=PathBuf::from(root);
        Self{pending:vec![root.clone()],root,active:None,buffer:vec![0;BUFFER_WORDS],offered:vec![],catalog:HashMap::new(),
            names:0,name_bytes:0,matched:0,fallback:0,prepared:batch_only,batch_only,expected_cursor:None}
    }

    /// Alimenta o catálogo nativo em lotes canceláveis; nenhuma linha é publicada
    /// antes de validar sua visibilidade. Limita memória e recusa geometrias anormais.
    fn catalog_batch(&mut self,py:Python<'_>,handle:usize,record_size:usize,cursor:u64,limit:usize)->PyResult<(Option<u64>,usize)> {
        if self.prepared || self.batch_only || self.expected_cursor.is_some_and(|x|x!=cursor)
            || !(1..=8192).contains(&limit) {
            return Err(pyo3::exceptions::PyValueError::new_err("Curso MFT inválido"));
        }
        let (next,count)=py.allow_threads(|| {
            walk_records(handle,record_size,cursor,limit,|reference,meta:Option<Metadata>| {
                if let Some((size,ticks,names))=meta {
                    for (parent,name) in names {
                        self.names+=1;self.name_bytes+=name.len();
                        if self.names>MAX_NAMES || self.name_bytes>MAX_NAME_BYTES {
                            return Err(io::Error::other("Limite de memória do catálogo MFT"));
                        }
                        let candidate=self.catalog.entry(parent).or_default().entry(name).or_insert((reference,size,ticks));
                        if *candidate!=(reference,size,ticks) {*candidate=(0,0,0);}
                    }
                }
                Ok(())
            })
        })?;
        self.expected_cursor=next;
        self.prepared=next.is_none();
        Ok((next,count))
    }

    fn next_batch(&mut self,py:Python<'_>,limit:usize)->PyResult<Batch> {
        if !(1..=8192).contains(&limit) {return Err(pyo3::exceptions::PyValueError::new_err("Lote inválido"))}
        Ok(py.allow_threads(||self.scan(limit))?)
    }
    fn approve_dirs(&mut self,approved:Vec<bool>)->PyResult<()> {
        if approved.len()!=self.offered.len() {return Err(pyo3::exceptions::PyValueError::new_err("Diretórios divergentes"))}
        for (path,allow) in self.offered.drain(..).zip(approved) {if allow {self.pending.push(path)}}
        Ok(())
    }
    /// Contadores agregados: nunca expõe os nomes não autorizados do catálogo.
    fn stats(&self)->(usize,usize,usize) {(self.names,self.matched,self.fallback)}
}

/// Enumeração em paralelo exclusivamente de metadados vivos. Cada trabalhador
/// mantém seu próprio handle, e o Python continua aprovando todos os diretórios.
#[pyclass]
pub struct ParallelScanner {
    workers: Vec<MftScanner>,
}

impl ParallelScanner {
    /// Distribui a fila entre trabalhadores sem duplicar caminhos ou mover handles.
    fn balance(&mut self) {
        loop {
            let low = (0..self.workers.len()).min_by_key(|&i| self.workers[i].pending.len()).unwrap();
            let high = (0..self.workers.len()).max_by_key(|&i| self.workers[i].pending.len()).unwrap();
            let n = self.workers[high].pending.len();
            let m = self.workers[low].pending.len();
            if n <= m + 1 { break; }
            let paths = self.workers[high].pending.split_off(n - (n - m) / 2);
            self.workers[low].pending.extend(paths);
        }
    }

    /// O orçamento total é compartilhado; o retorno reúne resultados na mesma
    /// ordem dos pedidos de aprovação. Falhas abortam todo o staging.
    fn scan(&mut self, limit: usize) -> io::Result<Batch> {
        if self.workers.iter().any(|w| !w.offered.is_empty()) {
            return Err(io::Error::other("Diretórios pendentes de aprovação"));
        }
        self.balance();
        let active = self.workers.iter().filter(|w| w.active.is_some() || !w.pending.is_empty()).count();
        if active == 0 { return Ok((vec![], vec![], 0, true)); }
        if active == 1 {
            let worker = self.workers.iter_mut()
                .find(|w| w.active.is_some() || !w.pending.is_empty()).unwrap();
            return worker.scan(limit);
        }
        let mut files = Vec::new();
        let mut dirs = Vec::new();
        let mut skipped = 0;
        let budget = limit / active;
        std::thread::scope(|scope| -> io::Result<()> {
            let mut jobs = Vec::new();
            for worker in self.workers.iter_mut().filter(|w| w.active.is_some() || !w.pending.is_empty()) {
                jobs.push(std::thread::Builder::new().spawn_scoped(scope, move || worker.scan(budget))?);
            }
            // Mesmo se uma leitura falhar, aguardar os demais trabalhadores.
            let mut failure = None;
            for job in jobs {
                match job.join() {
                    Ok(Ok((mut rows, mut paths, misses, _))) => {
                        files.append(&mut rows);
                        dirs.append(&mut paths);
                        skipped += misses;
                    }
                    Ok(Err(e)) => { failure = Some(e); }
                    Err(_) => { failure = Some(io::Error::other("Trabalhador Rust interrompido")); }
                }
            }
            match failure { Some(e) => Err(e), None => Ok(()) }
        })?;
        let done = self.workers.iter().all(|w| w.active.is_none() && w.pending.is_empty() && w.offered.is_empty());
        Ok((files, dirs, skipped, done))
    }
}

#[pymethods]
impl ParallelScanner {
    /// Até quatro leitores; a alternativa de um leitor permite comparar no Windows.
    #[new]
    fn new(root: String, threads: usize) -> PyResult<Self> {
        if !(1..=4).contains(&threads) {
            return Err(pyo3::exceptions::PyValueError::new_err("Número de leitores inválido"));
        }
        let mut workers = Vec::with_capacity(threads);
        for i in 0..threads {
            let mut worker = MftScanner::new(root.clone(), true);
            if i != 0 { worker.pending.clear(); }
            workers.push(worker);
        }
        Ok(Self { workers })
    }

    /// Libera o GIL; não compartilha handles nem conexão SQLite.
    fn next_batch(&mut self, py: Python<'_>, limit: usize) -> PyResult<Batch> {
        if limit < self.workers.len() || limit > 8192 {
            return Err(pyo3::exceptions::PyValueError::new_err("Lote inválido"));
        }
        Ok(py.allow_threads(|| self.scan(limit))?)
    }

    /// Aplica aprovação antes de enfileirar; limita memória da fila de diretórios.
    fn approve_dirs(&mut self, approved: Vec<bool>) -> PyResult<()> {
        let offered: usize = self.workers.iter().map(|w| w.offered.len()).sum();
        if approved.len() != offered {
            return Err(pyo3::exceptions::PyValueError::new_err("Diretórios divergentes"));
        }
        let mut flags = approved.into_iter();
        for worker in &mut self.workers {
            let count = worker.offered.len();
            worker.approve_dirs(flags.by_ref().take(count).collect())?;
        }
        let mut names = 0usize;
        let mut bytes = 0usize;
        for worker in &self.workers {
            names += worker.pending.len();
            for path in &worker.pending { bytes += path.as_os_str().len(); }
        }
        if names > 200_000 || bytes > 64 * 1024 * 1024 {
            return Err(io::Error::other("Limite de memória da fila Rust").into());
        }
        Ok(())
    }

    /// Compatibilidade com as métricas da enumeração em lotes original.
    fn stats(&self) -> (usize, usize, usize) {
        (0, 0, self.workers.iter().map(|w| w.fallback).sum())
    }
}
