// WinOptimus adapter for FlashTester 0.4.1 (MIT). No raw write or format commands.
// Upstream engine remains unchanged; this entrypoint exposes file-mode jobs only.
use flashtester::{app::{self, Job}, ctx::Ctx, fulltest::{self, Where, TestOpts}, platform, report::{Report, Status}};
use serde_json::json;
use std::{io::{self, BufRead, Write}, sync::{Arc, atomic::{AtomicBool, Ordering}}, time::Duration};

fn say(v: serde_json::Value) { let mut out=io::stdout().lock(); let _=writeln!(out,"{}",v); let _=out.flush(); }
fn fail(s: &str) -> i32 { say(json!({"type":"error","message":s})); 2 }
fn guid(s: &str) -> bool {
    let Some(g)=s.strip_prefix(r"\\?\Volume{").and_then(|s|s.strip_suffix("}\\")) else{return false};
    g.len()==36 && g.bytes().enumerate().all(|(i,c)| if [8,13,18,23].contains(&i) {c==b'-'} else {c.is_ascii_hexdigit()})
}
// Reuse upstream cleanup, but only for the previously empty, still-identical volume.
// Reject unrecognized files and reparse points rather than deleting user data.
fn empty_root(root: &std::path::Path) -> Result<(), String> {
    for ent in std::fs::read_dir(root).map_err(|e| e.to_string())? {
        let ent=ent.map_err(|e| e.to_string())?;
        let name=ent.file_name().to_string_lossy().to_ascii_lowercase();
        if !matches!(name.as_str(),"system volume information"|"$recycle.bin") {
            return Err("Volume is not empty.".into());
        }
        let p=ent.path();
        flashtester::dev::no_link(&p).map_err(|e| e.to_string())?;
        if !p.is_dir(){return Err("Unsafe system folder.".into())}
    }
    Ok(())
}
fn numbered(name:&str, prefix:&str, suffix:&str)->bool {
    name.strip_prefix(prefix).and_then(|n|n.strip_suffix(suffix))
        .is_some_and(|n|n.len()==5 && n.bytes().all(|b|b.is_ascii_digit()))
}
fn cleanup(root:&std::path::Path, vol:&platform::VolumeInfo, disk:&platform::DiskInfo)->Result<(),String>{
    let (now, d)=platform::check_path(root)?;
    let d=d.ok_or("Disk disappeared during cleanup.")?;
    disk.check_identity(&d)?;
    if d.protected.is_some() || d.bus!=disk.bus || !now.guid.eq_ignore_ascii_case(&vol.guid) || now.extents!=vol.extents {
        return Err("Volume changed; cleanup refused.".into())
    }
    let dir=fulltest::data_dir(root);
    flashtester::dev::no_link(&dir).map_err(|e|e.to_string())?;
    if dir.exists(){
        for entry in std::fs::read_dir(&dir).map_err(|e|e.to_string())? {
            let entry=entry.map_err(|e|e.to_string())?;
            let path=entry.path();
            flashtester::dev::no_link(&path).map_err(|e|e.to_string())?;
            let name=entry.file_name().to_string_lossy().into_owned();
            if name=="probe" && path.is_dir(){
                for f in std::fs::read_dir(path).map_err(|e|e.to_string())? {
                    let f=f.map_err(|e|e.to_string())?;
                    flashtester::dev::no_link(&f.path()).map_err(|e|e.to_string())?;
                    if !f.file_type().map_err(|e|e.to_string())?.is_file() || !numbered(&f.file_name().to_string_lossy(),"probe",".ftp"){
                        return Err("Unexpected file in probe folder; cleanup refused.".into())
                    }
                }
            }else if !entry.file_type().map_err(|e|e.to_string())?.is_file() || !(name=="manifest.json" || numbered(&name,"",".ftd")){
                return Err("Unexpected test folder entry; cleanup refused.".into())
            }
        }
        fulltest::clean(root).map_err(|e|e.to_string())?;
        if dir.exists(){return Err("Test folder remains after cleanup.".into())}
    }
    empty_root(root)
}
fn execute(root:std::path::PathBuf, vol:platform::VolumeInfo, disk:platform::DiskInfo, probe:bool, ctx:&Ctx)->Report {
    let w=Where::Dir{root:root.clone(),vol:vol.clone(),disk:Some(disk.clone())};
    let job=if probe {Job::Probe{w}} else {Job::Test{w,o:TestOpts{keep:false,..TestOpts::default()}}};
    // Unlike the standalone GUI, WinOptimus promises a reusable empty volume after cancellation.
    // Upstream's keep=false only cleans successful full tests.
    let mut rep=app::run(&job,ctx);
    ctx.phase("Cleaning",0);
    match cleanup(&root,&vol,&disk) {
        Ok(())=>rep.notes.push("WinOptimus: temporary data cleanup verified.".into()),
        Err(e)=>{
            let headline=rep.verdict.headline.clone();
            rep.set(Status::Error,format!("{headline} Cleanup not confirmed: {e}"));
        }
    }
    rep
}
fn run() -> i32 {
    let a: Vec<String>=std::env::args().skip(1).collect();
    if a.len()==1 && a[0]=="--version" {say(json!({"type":"version","engine":"FlashTester 0.4.1","protocol":1}));return 0}
    if a.len()!=6 || !matches!(a[0].as_str(),"probe"|"test") || !guid(&a[1]) {return fail("Invalid file-mode request.")}
    let Ok(n)=a[2].parse::<u32>() else{return fail("Invalid disk ID.")};
    let Ok(offset)=a[3].parse::<u64>() else{return fail("Invalid offset.")};
    let Ok(length)=a[4].parse::<u64>() else{return fail("Invalid length.")};
    let Ok(size)=a[5].parse::<u64>() else{return fail("Invalid size.")};
    if n==0 || offset==0 || length==0 || offset.checked_add(length).is_none_or(|x|x>size) {return fail("Protected or invalid disk geometry.")}
    let root=std::path::PathBuf::from(&a[1]);
    let (v,d)=match platform::check_path(&root) {Ok(x)=>x,Err(e)=>return fail(&e)};
    let Some(d)=d else{return fail("Volume is not on one identified disk.")};
    if !matches!(d.bus.as_str(),"USB"|"SD"|"MMC") || d.protected.is_some() || d.id!=n.to_string() ||
        d.instance_id.is_empty() || d.size!=size || !v.guid.eq_ignore_ascii_case(&a[1]) ||
        v.extents!=vec![(n.to_string(),offset,length)] || v.free<68*1024*1024 {
        return fail("Drive identity, geometry or transport differs from the authorized USB/SD/MMC volume.");
    }
    if a[0]=="probe" && !matches!(v.fs.to_ascii_uppercase().as_str(),"NTFS"|"EXFAT") {return fail("Quick probe requires NTFS or exFAT; use full test on FAT32.")}
    // No prior FlashTester directory may be reused or deleted.
    if let Err(e)=empty_root(&root){return fail(&e)}
    let ctx=Ctx::new(); let c=ctx.clone();
    std::thread::spawn(move||{let mut b=String::new(); let _=io::stdin().lock().read_line(&mut b); c.cancel();});
    let done=Arc::new(AtomicBool::new(false)); let finished=done.clone(); let c=ctx.clone();
    let th=std::thread::spawn(move||{while !finished.load(Ordering::Acquire){
        let s=c.status(); say(json!({"type":"progress","phase":s.phase,"done":s.done,"total":s.total})); std::thread::sleep(Duration::from_millis(250));
    }});
    say(json!({"type":"started"}));
    let rep=execute(root,v,d,a[0]=="probe",&ctx);
    done.store(true,Ordering::Release); let _=th.join();
    let exit=rep.exit_code(); say(json!({"type":"result","report":rep})); exit
}
fn main(){std::process::exit(run());}

// This entrypoint is compiled ONLY by cargo test. Production cannot admit VHDs.
#[cfg(test)]
mod lifecycle {
    use super::*;
    #[test]
    fn native_file_lifecycle() {
        let guid=std::env::var("WINOPTIMUS_FLASH_LAB_GUID").expect("isolated CI VHD required");
        let n=std::env::var("WINOPTIMUS_FLASH_LAB_DISK").expect("isolated CI disk required");
        assert!(super::guid(&guid));
        let root=std::path::PathBuf::from(&guid);
        let (vol,disk)=platform::check_path(&root).unwrap();
        let disk=disk.unwrap();
        assert_eq!(disk.id,n);
        assert_eq!(disk.bus,"File-backed virtual");
        assert!(disk.protected.is_none());
        assert_eq!(disk.size,1024*1024*1024);
        assert_eq!(vol.label,"WOPT_FLASH_LAB");
        assert_eq!(vol.fs,"NTFS");
        assert_eq!(vol.extents.len(),1);
        assert_eq!(vol.extents[0].0,n);
        assert!(vol.guid.eq_ignore_ascii_case(&guid));
        let run=|probe,ctx:&Ctx| {
            empty_root(&root).unwrap();
            let rep=execute(root.clone(),vol.clone(),disk.clone(),probe,ctx);
            println!("REPORT {}",serde_json::to_string(&rep).unwrap());
            empty_root(&root).unwrap();
            assert!(!fulltest::data_dir(&root).exists());
            assert!(rep.notes.iter().any(|n|n=="WinOptimus: temporary data cleanup verified."));
            rep
        };
        let ctx=Ctx::new();
        let c=ctx.clone();
        let completed=Arc::new(AtomicBool::new(false));
        let finish=completed.clone();
        let cancel=std::thread::spawn(move||{
            while !finish.load(Ordering::Acquire) {
                let s=c.status();
                if s.phase=="Writing" && s.done>0 {
                    c.cancel();
                    return true;
                }
                std::thread::sleep(Duration::from_millis(1));
            }
            false
        });
        let rep=run(false,&ctx);
        completed.store(true,Ordering::Release);
        assert!(cancel.join().unwrap(),"did not observe actual writing before cancellation");
        assert_eq!(rep.verdict.status,Status::Cancelled);
        assert!(rep.tested>0,"cancelled test must have written real data");
        let rep=run(true,&Ctx::new());
        assert_eq!(rep.verdict.status,Status::Ok);
        let probe=rep.probe.unwrap();
        assert!(probe.positions.len()>=16);
        assert_eq!(probe.status.matches('o').count(),probe.positions.len());
        let rep=run(false,&Ctx::new());
        assert_eq!(rep.verdict.status,Status::Ok);
        assert!(rep.tested>800*1024*1024);
        assert!(!rep.verify.is_empty());
        assert_eq!(rep.verify.last().unwrap().tally.ok*512,rep.tested);
    }
}
