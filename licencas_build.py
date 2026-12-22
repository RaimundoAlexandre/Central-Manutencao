"""Registra as dependências efetivamente instaladas e copia seus avisos de licença."""
from importlib.metadata import distributions
from pathlib import Path
import shutil
import sys

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
lines = ["Dependências presentes no ambiente de compilação (inclui ferramentas de build)."]
for dist in sorted(distributions(), key=lambda d: (d.metadata.get("Name") or "").lower()):
    name = dist.metadata.get("Name") or "desconhecido"
    folder = out / "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
    folder.mkdir(exist_ok=True)
    lines.append(f"{name} {dist.version} | https://pypi.org/project/{name}/{dist.version}/")
    for file in dist.files or ():
        if file.name.lower().startswith(("license", "licence", "copying", "notice", "copyright")):
            src = Path(dist.locate_file(file))
            if src.is_file():
                # Preserve directory context to avoid overwriting notices with identical names.
                dst = folder / "__".join(file.parts)
                shutil.copyfile(src, dst)
for name in ("LICENSE.txt", "LICENSE", "LICENSE.rst"):
    src = Path(sys.base_prefix) / name
    if src.is_file():
        shutil.copyfile(src, out / ("Python-" + name))
lines += ["", "Python: " + sys.version, "https://www.python.org/downloads/source/",
          "Qt/PySide6: https://code.qt.io/ e https://download.qt.io/official_releases/QtForPython/",
          "Avisos disponíveis localmente; a lista não garante conformidade integral."]
(out / "DEPENDENCIAS.txt").write_text("\n".join(lines), encoding="utf8")
