"""Valida diretamente os até três lançamentos estáveis anteriores à versão candidata.

A base de suporte 1.3.13 fixa o protocolo, não uma cadeia de instaladores intermediários.
O runner reutiliza o único candidato compilado e executa os binários anteriores
em instalações temporárias, sem tocar em instalações de usuários.
"""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from versao import VERSION

BASE = (1, 3, 13)
MAX_ANTERIORES = 3


def anteriores(tags, candidata=VERSION):
    """Seleciona por ordem numérica, ignorando versões anteriores à base."""
    def numero(tag):
        return tuple(map(int, tag.removeprefix("v").split(".")))
    validas = {tag for tag in tags if re.fullmatch(r"v\d+\.\d+\.\d+", tag)
               and BASE <= numero(tag) < numero(candidata)}
    return sorted(validas, key=numero, reverse=True)[:MAX_ANTERIORES]


def main():
    # A API autenticada exclui explicitamente rascunhos e pré-releases.
    tags = subprocess.check_output(
        ["gh", "api", "--paginate", "repos/" + os.environ["GITHUB_REPOSITORY"] +
         "/releases?per_page=100", "--jq",
         ".[] | select(.draft == false and .prerelease == false) | .tag_name"],
        text=True).splitlines()
    selecionadas = anteriores(tags)
    if not selecionadas:
        raise RuntimeError("Nenhuma versão estável compatível encontrada para validação.")
    for tag in selecionadas:
        print("Validando salto direto:", tag, "->", VERSION, flush=True)
        with tempfile.TemporaryDirectory(prefix="WinOptimus-Release-") as tmp:
            pasta = Path(tmp)
            subprocess.run(["gh", "release", "download", tag, "--dir", tmp,
                            "--pattern", "WinOptimus-Setup.exe*"], check=True)
            setup = pasta / "WinOptimus-Setup.exe"
            esperado = (pasta / "WinOptimus-Setup.exe.sha256").read_text("utf-8-sig").split()[0]
            with setup.open("rb") as arquivo:
                if hashlib.file_digest(arquivo, "sha256").hexdigest() != esperado.lower():
                    raise ValueError("Instalador anterior inválido: " + tag)
            # Extrai os módulos originais da tag publicada; em vez de testar
            # o preparador novo, exercita o código que o usuário já possui.
            for nome in ("incremental", "atualizador", "versao"):
                (pasta / (nome + ".py")).write_bytes(subprocess.check_output(
                    ["git", "show", f"{tag}:{nome}.py"]))
            env = dict(os.environ, WINOPTIMUS_OLD_SETUP=str(setup),
                       WINOPTIMUS_OLD_SOURCE=str(pasta), WINOPTIMUS_OLD_TAG=tag)
            subprocess.run([sys.executable, "testar_migracao.py"], check=True, env=env)


if __name__ == "__main__":
    main()
