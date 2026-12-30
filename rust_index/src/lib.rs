//! Varredura de metadados em lotes. Não abre conteúdo, não grava banco ou volume.
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
#[cfg(not(windows))]
use std::fs::{self, Metadata, ReadDir};
#[cfg(windows)]
mod win32;
#[cfg(windows)]
mod mft;
#[cfg(windows)]
mod mft_scan;
#[cfg(windows)]
use win32::Directory as ReadDir;
use std::io;
use std::path::{Path, PathBuf};
#[cfg(not(windows))]
use std::time::UNIX_EPOCH;

type FileRow = (String, String, u64, f64);
type Directory = (String, String);
type Batch = (Vec<FileRow>, Vec<Directory>, usize, bool);

/// Caminhos inválidos para a ponte Unicode não podem ser substituídos silenciosamente.
fn path_text(path: &Path) -> io::Result<String> {
    path.to_str().map(str::to_owned).ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidData, "Caminho não representável em Unicode")
    })
}

#[cfg(not(windows))]
fn timestamp(meta: &Metadata) -> io::Result<f64> {
    Ok(match meta.modified()?.duration_since(UNIX_EPOCH) {
        Ok(d) => d.as_secs_f64(),
        Err(e) => -e.duration().as_secs_f64(),
    })
}

#[cfg(windows)]
fn open_directory(path: &Path) -> io::Result<ReadDir> {win32::Directory::open(path)}
#[cfg(not(windows))]
fn open_directory(path: &Path) -> io::Result<ReadDir> {fs::read_dir(path)}

#[pyclass]
struct Scanner {
    root: PathBuf,
    pending: Vec<PathBuf>,
    active: Option<(PathBuf, ReadDir)>,
    /// Somente diretórios devolvidos ao Python podem ser aprovados para a fila.
    offered: Vec<PathBuf>,
}

impl Scanner {
    /// Limita o trabalho de cada chamada mesmo em árvores sem arquivos.
    fn read_batch(&mut self, limit: usize) -> io::Result<Batch> {
        let mut files = Vec::new();
        let mut dirs = Vec::new();
        let mut skipped = 0;
        if !self.offered.is_empty() {
            return Err(io::Error::new(io::ErrorKind::InvalidInput, "Diretórios pendentes de revisão"));
        }
        for _ in 0..limit {
            if self.active.is_none() {
                let Some(folder) = self.pending.pop() else {
                    let done = dirs.is_empty();
                    return Ok((files, dirs, skipped, done));
                };
                match open_directory(&folder) {
                    Ok(it) => self.active = Some((folder, it)),
                    Err(e) if folder == self.root => return Err(e),
                    Err(_) => { skipped += 1; continue; }
                }
            }
            let Some((_, iterator)) = self.active.as_mut() else {
                return Err(io::Error::new(io::ErrorKind::Other, "Iterador não iniciado"));
            };
            let next = iterator.next();
            let entry = match next {
                None => { self.active = None; continue; }
                Some(Err(e)) => {
                    if self.active.take().map(|x| x.0 == self.root).unwrap_or(false) {
                        return Err(e);
                    }
                    skipped += 1;
                    continue;
                }
                Some(Ok(entry)) => entry,
            };
            #[cfg(windows)]
            let (name_os, path, directory, regular, modified, size) = {
                let folder = &self.active.as_ref().ok_or_else(|| io::Error::other("Iterador ausente"))?.0;
                let path = folder.join(&entry.name);
                (entry.name, path, entry.directory, entry.regular, entry.modified, entry.size)
            };
            #[cfg(not(windows))]
            let (name_os, path, directory, regular, modified, size) = {
                let meta=match entry.metadata() {
                    Ok(value)=>value,
                    Err(_)=>{skipped+=1;continue;}
                };
                if meta.file_type().is_symlink() {continue;}
                let modified=match timestamp(&meta) {
                    Ok(value)=>value,
                    Err(_)=>{skipped+=1;continue;}
                };
                (entry.file_name(),entry.path(),meta.is_dir(),meta.is_file(),modified,meta.len())
            };
            // Normalização e exclusões Unicode ficam com Python.
            if directory || regular {
                let name=name_os.into_string().map_err(|_| {
                    io::Error::new(io::ErrorKind::InvalidData, "Nome não representável em Unicode")
                })?;
                let text=path_text(&path)?;
                if directory {
                    self.offered.push(path);
                    dirs.push((name,text));
                } else {
                    files.push((name,text,size,modified));
                }
            }
        }
        Ok((files, dirs, skipped, false))
    }
}

#[pymethods]
impl Scanner {
    #[new]
    fn new(root: String) -> Self {
        let root = PathBuf::from(root);
        Self { pending: vec![root.clone()], root, active: None, offered: Vec::new() }
    }

    /// A leitura nativa não segura o GIL. Interfaces Python continuam responsivas.
    fn next_batch(&mut self, py: Python<'_>, limit: usize) -> PyResult<Batch> {
        if !(1..=8192).contains(&limit) {
            return Err(PyValueError::new_err("Lote fora do intervalo 1–8192"));
        }
        Ok(py.detach(|| self.read_batch(limit))?)
    }

    /// Conserva as regras de exclusão Unicode decididas pelo Python.
    fn approve_dirs(&mut self, approved: Vec<bool>) -> PyResult<()> {
        if approved.len() != self.offered.len() {
            return Err(PyValueError::new_err("Quantidade de diretórios divergente"));
        }
        for (path, allow) in self.offered.drain(..).zip(approved) {
            if allow { self.pending.push(path); }
        }
        Ok(())
    }
}

#[pymodule(gil_used = true)]
fn winoptimus_index(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Scanner>()?;
    #[cfg(windows)]
    m.add_function(wrap_pyfunction!(mft::mft_read_batch, m)?)?;
    #[cfg(windows)]
    m.add_function(wrap_pyfunction!(mft::mft_walk_batch, m)?)?;
    #[cfg(windows)]
    m.add_class::<mft_scan::MftScanner>()?;
    #[cfg(windows)]
    m.add_class::<mft_scan::ParallelScanner>()?;
    m.add("API_VERSION", 1)?;
    Ok(())
}
