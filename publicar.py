"""
Manda para o GitHub o que mudou na pasta do projeto (histórico e scripts).
A página (index.html + s/) é publicada dentro do app da agenda: LGRSV/agenda-iphone, pasta marketplace/
(https://lgrsv.github.io/agenda-iphone/marketplace/). O repositório marketplace não publica mais a página.
dados/, fotos/, planilhas/, index.html e s/ ficam fora pelo .gitignore.

    python publicar.py ["mensagem"] [--proj PASTA]
"""

import argparse
import os
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))


AGENDA = os.path.join(os.path.dirname(AQUI), "agenda-iphone")  # LGRSV/agenda-iphone: a página mora em marketplace/
# Worktree só de publicação, sempre na main (o clone acima muda de branch quando alguém desenvolve; em 19/10 isso travou os pushes)
PUBLICAR = os.path.join(os.path.expanduser("~"), "agenda-iphone-publicar")
if os.path.exists(os.path.join(PUBLICAR, ".git")):
    AGENDA = PUBLICAR
PASTA_AGENDA = "marketplace"


def publicar_na_agenda(proj, msg):
    """Copia index.html e as tiras s/ para agenda-iphone/marketplace/ e manda só essa pasta para o GitHub."""
    destino = os.path.join(AGENDA, PASTA_AGENDA)
    if not os.path.exists(os.path.join(AGENDA, ".git")):  # num worktree .git é arquivo
        print("Agenda: clone de agenda-iphone não encontrado em", AGENDA)
        return 1
    git = lambda *a: subprocess.run(["git", "-C", AGENDA, *a], capture_output=True, text=True, encoding="utf-8")
    limpar_alheios(git)
    p = git("pull", "--rebase", "--autostash")  # o app recebe commits de outros lugares o tempo todo
    if p.returncode:
        print("Agenda: pull falhou:", (p.stderr or p.stdout).strip()[-600:])
        git("rebase", "--abort")
    os.makedirs(os.path.join(destino, "s"), exist_ok=True)
    shutil.copyfile(os.path.join(proj, "index.html"), os.path.join(destino, "index.html"))
    tiras = set(os.listdir(os.path.join(proj, "s")))
    for f in tiras:
        alvo = os.path.join(destino, "s", f)
        if not os.path.exists(alvo):  # tira não muda depois de criada
            shutil.copyfile(os.path.join(proj, "s", f), alvo)
    for f in set(os.listdir(os.path.join(destino, "s"))) - tiras:
        os.remove(os.path.join(destino, "s", f))
    git("add", "-A", "--", PASTA_AGENDA)
    if git("diff", "--cached", "--quiet").returncode == 0:
        print("Agenda: nada mudou.")
        return 0
    c = git("commit", "-m", "Marketplace: " + msg.split("\n")[0], "--", PASTA_AGENDA)
    if c.returncode:
        print("Agenda: commit falhou:", c.stderr or c.stdout)
        return 1
    for _ in range(3):  # outro push no meio do caminho: busca de novo e tenta outra vez
        r = git("push", "origin", "HEAD:main")
        if r.returncode == 0:
            print("Agenda: publicado.")
            return 0
        git("pull", "--rebase", "--autostash")
    print("Agenda: push falhou:", r.stderr.strip())
    avisar_falha("o envio ao GitHub foi recusado: " + r.stderr.strip()[-200:])
    return r.returncode


def limpar_alheios(git):
    """01/12/2026: o worktree de publicação é só do Marketplace. De 17 a 30/11 a página parou porque havia
    alterações e arquivos soltos de OUTRAS partes do app aqui (desktop.css/js, pc.js...), e o pull --rebase
    abortava em silêncio ("untracked working tree files would be overwritten"). Agora tudo o que não é
    marketplace/ vai para dados/backup_publicar/<data> e sai do caminho antes do pull."""
    import datetime
    st = git("status", "--porcelain", "--untracked-files=all")
    alheios = []
    for linha in st.stdout.splitlines():
        caminho = linha[3:].strip().strip('"')
        if " -> " in caminho:
            caminho = caminho.split(" -> ")[-1]
        if caminho and not caminho.startswith(PASTA_AGENDA + "/"):
            alheios.append((linha[:2], caminho))
    if not alheios:
        return
    pasta = os.path.join(AQUI, "dados", "backup_publicar", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    for _, caminho in alheios:
        origem = os.path.join(AGENDA, caminho)
        if os.path.isfile(origem):
            alvo = os.path.join(pasta, caminho)
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            shutil.copy2(origem, alvo)
    rastreados = [c for s, c in alheios if s != "??"]
    if rastreados:
        git("checkout", "--", *rastreados)
    for s, c in alheios:
        if s == "??":
            try:
                os.remove(os.path.join(AGENDA, c))
            except OSError:
                pass
    print(f"Agenda: {len(alheios)} arquivo(s) fora do marketplace/ tirados do caminho (cópia em {pasta}).")


def avisar_falha(motivo):
    """Avisa o João pelo Jarvis no máximo 1 vez por dia quando a página não consegue ser publicada."""
    import datetime
    marca = os.path.join(AQUI, "dados", "aviso_publicar.txt")
    hoje = datetime.date.today().isoformat()
    try:
        if open(marca, encoding="utf-8").read().strip() == hoje:
            return
    except OSError:
        pass
    try:
        sys.path.insert(0, os.path.join(os.path.expanduser("~"), "whatsapp-mcp"))
        from aviso import avisar
        if avisar("Marketplace: a página de oportunidades não foi atualizada no site, " + motivo):
            with open(marca, "w", encoding="utf-8") as f:
                f.write(hoje)
    except Exception as e:
        print("Agenda: não consegui avisar o João:", e)


def publicar(proj, msg):
    erro_agenda = 0
    if os.path.abspath(proj) == AQUI:  # só o projeto iPhone/TV/videogame; o aluguel continua no repositório dele
        erro_agenda = publicar_na_agenda(proj, msg)  # falha aqui não pode mais passar em silêncio (tarefa saía 0x0)
    git = lambda *a: subprocess.run(["git", "-C", proj, *a], capture_output=True, text=True, encoding="utf-8")
    git("add", "-A")
    if git("diff", "--cached", "--quiet").returncode == 0:
        print("GitHub: nada mudou.")
        return erro_agenda
    c = git("commit", "-m", msg)
    if c.returncode:
        print("GitHub: commit falhou:", c.stderr or c.stdout)
        return 1
    git("pull", "--rebase", "-X", "theirs")  # se a página foi mexida direto no GitHub, mantém a nossa
    r = git("push", "origin", "HEAD:main")
    print("GitHub:", "publicado." if r.returncode == 0 else "push falhou: " + r.stderr.strip())
    return r.returncode or erro_agenda


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("msg", nargs="?", default="Atualização da coleta")
    ap.add_argument("--proj", default=AQUI)
    a = ap.parse_args()
    sys.exit(publicar(a.proj, a.msg))
