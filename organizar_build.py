import shutil
from pathlib import Path
from gerar_incremental import build
root=Path("dist/WinOptimus")
slot=root/"App/A"
slot.mkdir(parents=True)
for name in ("WinOptimus.exe","_internal","Licencas"):
    shutil.move(str(root/name),str(slot/name))
(root/"App/current.txt").write_text("A\n",encoding="ascii")
build(slot,Path("release/incremental"))
