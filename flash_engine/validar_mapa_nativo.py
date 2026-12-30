"""Consume actual Rust reports and live marks, never a generated/mocked result."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from mapa_flash import vivo,final
from capacidade_flash import resultado,EXIT
s=Path(sys.argv[1]).read_text(encoding="utf-8-sig")
reports=[json.loads(l.split("REPORT ",1)[1]) for l in s.splitlines() if l.startswith("REPORT ")]
marks=next(json.loads(l.split("LIVE_QUICK ",1)[1]) for l in s.splitlines() if l.startswith("LIVE_QUICK "))
full_live=next(json.loads(l.split("LIVE_FULL ",1)[1]) for l in s.splitlines() if l.startswith("LIVE_FULL "))
assert len(reports)==3
def alvo(r):
    t=r["target"];v=t["volume"];d=t["disk"]
    return dict(VolumePath=v["guid"],DiskNumber=int(d["id"]),Offset=v["extents"][0][1],Size=v["extents"][0][2],DiskSize=d["size"],BusType=d["bus"],SizeRemaining=v["free"])
cancel,quick,full=reports
for r in reports:
    a=alvo(r);rr=resultado(r,EXIT[r["verdict"]["status"]],a,r["command"]=="probe")
    assert rr["status"]==r["verdict"]["status"]
    assert len(rr["mapa"])==160
    print(r["command"],rr["status"],{i:rr["mapa"].count(i) for i in range(4)})
a=alvo(quick)
first=next(i for i,m in enumerate(marks) if m[2]=="probe-written")
before=vivo(a,True,dict(marks=marks[:first+1]))
after=vivo(a,True,dict(marks=marks))
assert before.count(1)==1 and before.count(0)==159
assert after.count(2)>0 and after.count(3)==0
assert final(a,True,quick).count(2)>0
assert vivo(alvo(full),False,full_live[0]).count(1)>0
assert vivo(alvo(full),False,full_live[1]).count(2)>0
assert final(alvo(full),False,full).count(2)==160
assert final(alvo(cancel),False,cancel).count(1)>0 and final(alvo(cancel),False,cancel).count(0)>0
print("Actual native write/read events and report maps validated.")
