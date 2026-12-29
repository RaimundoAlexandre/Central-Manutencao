// WinOptimus adapter for FlashTester 0.4.1 (MIT). No raw write or format commands.
// Upstream engine remains unchanged; this entrypoint exposes file-mode jobs only.
use flashtester::{app::{self, Job}, ctx::Ctx, fulltest::{Where, TestOpts}, platform};
use serde_json::json;
use std::{io::{self, BufRead, Write}, sync::{Arc, atomic::{AtomicBool, Ordering}}, time::Duration};

fn say(v: serde_json::Value) { let mut out=io::stdout().lock(); let _=writeln!(out,"{}",v); let _=out.flush(); }
fn fail(s: &str) -> i32 { say(json!({"type":"error","message":s})); 2 }
fn guid(s: &str) -> bool {
    let Some(g)=s.strip_prefix(r"\\?\Volume{").and_then(|s|s.strip_suffix("}\\")) else{return false};
    g.len()==36 && g.bytes().enumerate().all(|(i,c)| if [8,13,18,23].contains(&i) {c==b'-'} else {c.is_ascii_hexdigit()})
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
    // Strictly reject unexpected entries; no existing FlashTester directory can be reused.
    let entries=match std::fs::read_dir(&root) {Ok(e)=>e,Err(e)=>return fail(&e.to_string())};
    for ent in entries {
        let Ok(ent)=ent else{return fail("Cannot inspect volume root.")};
        let name=ent.file_name().to_string_lossy().to_ascii_lowercase();
        if !matches!(name.as_str(),"system volume information"|"$recycle.bin") {return fail("Volume is not empty.")}
        let p=ent.path();
        if flashtester::dev::no_link(&p).is_err() || !p.is_dir(){return fail("Unsafe system folder.")}
    }
    let w=Where::Dir{root,vol:v,disk:Some(d)};
    let ctx=Ctx::new(); let c=ctx.clone();
    std::thread::spawn(move||{let mut b=String::new(); let _=io::stdin().lock().read_line(&mut b); c.cancel();});
    let done=Arc::new(AtomicBool::new(false)); let finished=done.clone(); let c=ctx.clone();
    let th=std::thread::spawn(move||{while !finished.load(Ordering::Acquire){
        let s=c.status(); say(json!({"type":"progress","phase":s.phase,"done":s.done,"total":s.total})); std::thread::sleep(Duration::from_millis(250));
    }});
    let job=if a[0]=="probe" {Job::Probe{w}} else {Job::Test{w,o:TestOpts{keep:false,..TestOpts::default()}}};
    say(json!({"type":"started"}));
    let rep=app::run(&job,&ctx);
    done.store(true,Ordering::Release); let _=th.join();
    let exit=rep.exit_code(); say(json!({"type":"result","report":rep})); exit
}
fn main(){std::process::exit(run());}
