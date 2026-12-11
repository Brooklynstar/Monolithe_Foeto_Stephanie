#!/usr/bin/env python3
"""Publie un instantané dont le parent est la branche publique."""
import argparse
import io
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile

CIRCUIT = {
    ".github/publication/publier-bordeaux.py",
    ".github/publication/README-public.md",
    ".github/workflows/publier-bordeaux.yml",
}
REF_SOURCE = "refs/remotes/developpement/monolithe-bordeaux"
BRANCHE = "refs/heads/monolithe-bordeaux"
DEPOT_PUBLIC = "Brooklynstar/Monolithe_Foeto_Stephanie"
URL_PUBLIQUE = "https://github.com/" + DEPOT_PUBLIC + ".git"
RACINES = {
    ".githooks", "admin", "archives", "BAMARA", "docs", "hub", "Macro", "micro",
    "pack_telephone", "Radio", "references_pdf", "tests",
}
FICHIERS = {".gitignore", "LICENSE", "pack_telephone.py", "pack_telephone.zip", "serveur.bat", "serveur.command"}
INTERDITS = {
    ".env", ".venv", ".venv-windows", "arrivee", "archive", "photos", "rejets",
    "bamara.json", "base_locale.txt", "hub.sqlite", "hub.sqlite-wal", "hub.sqlite-shm",
}
MOTIFS = [
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{35,}|(?:AKIA|ASIA)[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{12,}|AIza[A-Za-z0-9_-]{35})\b",
    rb"https?://[^/\s\"'<>]+:[^/\s\"'<>]+@",
    rb"(?:/" + rb"Users/[^/\s]+/|[A-Z]:\\Users\\[^\\\s]+\\)",
]


def git(*args, env=None, data=None):
    return subprocess.check_output(["git", *args], env=env, input=data)


def chemin_sensible(chemin):
    return (any(part in INTERDITS or part.startswith((".env.", ".venv-")) for part in chemin.parts)
            or chemin.suffix.lower() in {".sqlite", ".sqlite3", ".db", ".docx", ".pem", ".key", ".pfx", ".p12"}
            or chemin.as_posix() in {"hub/index.json", "hub/biblio/manifest.json"})


def verifier(chemin, contenu, dans_archive=False):
    if (chemin_sensible(chemin) or contenu.startswith(b"SQLite format 3\0")
            or any(re.search(motif, contenu) for motif in MOTIFS)):
        raise SystemExit(f"Élément à retirer ou à examiner avant publication ({chemin}).")
    fichier = io.BytesIO(contenu)
    if zipfile.is_zipfile(fichier):
        if dans_archive:
            raise SystemExit(f"Archive imbriquée à examiner ({chemin}).")
        with zipfile.ZipFile(fichier) as archive:
            for membre in archive.infolist():
                if not membre.is_dir():
                    verifier(PurePosixPath(membre.filename), archive.read(membre), dans_archive=True)


def instantane(revision, env, circuit):
    index = []
    lignes_source = [ligne for ligne in git("ls-tree", "-r", "-z", revision).split(b"\0")
                     if not ligne.partition(b"\t")[2].startswith(b".github/")]
    lignes_circuit = git("ls-tree", "-r", "-z", circuit, "--", *sorted(CIRCUIT)).split(b"\0")
    for ligne in lignes_source + lignes_circuit:
        if not ligne:
            continue
        description, chemin_brut = ligne.split(b"\t", 1)
        mode, genre, objet = description.split()
        chemin = PurePosixPath(chemin_brut.decode("utf-8"))
        if chemin.parts[0] not in RACINES and chemin.as_posix() not in FICHIERS | CIRCUIT:
            continue
        if genre != b"blob" or mode not in {b"100644", b"100755"}:
            raise SystemExit(f"Type de fichier à examiner ({chemin}).")
        verifier(chemin, git("cat-file", "blob", objet.decode()))
        index.append(description + b"\t" + chemin_brut + b"\0")
    readme = Path(__file__).with_name("README-public.md").read_bytes()
    verifier(PurePosixPath("README.md"), readme)
    objet = git("hash-object", "-w", "--stdin", data=readme).strip()
    index.append(b"100644 blob " + objet + b"\tREADME.md\0")
    git("update-index", "-z", "--index-info", env=env, data=b"".join(index))
    return git("write-tree", env=env).decode().strip()


def publier(args):
    revision = args.commit.lower()
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise SystemExit("Indiquer le SHA complet du commit à publier.")
    git("merge-base", "--is-ancestor", revision, args.ref_source)
    if args.tag and (not re.fullmatch(r"bordeaux-v\d+\.\d+\.\d+(?:-[a-zA-Z0-9.]+)?", args.tag)
                     or not args.notes.strip()):
        raise SystemExit("Une release nécessite un tag bordeaux-vX.Y.Z et des notes.")
    if (args.notes or args.brouillon) and not args.tag:
        raise SystemExit("Indiquer le tag associé à la release.")
    if args.tag and args.destination != URL_PUBLIQUE:
        raise SystemExit("Une release nécessite la destination publique prévue.")
    if args.tag and git("ls-remote", "--tags", args.destination, "refs/tags/" + args.tag):
        raise SystemExit("Ce tag public existe déjà.")

    git("fetch", "--no-tags", args.destination, BRANCHE)
    parent = git("rev-parse", "FETCH_HEAD").decode().strip()
    with tempfile.TemporaryDirectory(prefix="publication-bordeaux-") as temporaire:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(temporaire) / "index")}
        circuit = revision if args.installer_circuit else parent
        arbre = instantane(revision, env, circuit)
    subprocess.run(["git", "diff", "--stat", parent, arbre], check=True)

    if args.simulation:
        print("Simulation terminée. Une publication réelle créerait au plus un commit public.")
        return

    if arbre == git("rev-parse", parent + "^{tree}").decode().strip():
        commit = parent
    else:
        commit = git("commit-tree", arbre, "-p", parent, "-m", "Publie une version consolidée de Monolithe Bordeaux")
        commit = commit.decode().strip()
        git("push", args.destination, commit + ":" + BRANCHE)
    print(f"Version publique : {commit}", flush=True)

    if args.tag:
        commande = ["gh", "release", "create", args.tag, "--repo", DEPOT_PUBLIC,
                    "--target", commit, "--title", "Monolithe Bordeaux " + args.tag,
                    "--notes", args.notes]
        if args.brouillon:
            commande.append("--draft")
        subprocess.run(commande, check=True)


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--commit", required=True)
    analyseur.add_argument("--destination", default=URL_PUBLIQUE)
    analyseur.add_argument("--tag", default="")
    analyseur.add_argument("--notes", default="")
    analyseur.add_argument("--simulation", action="store_true")
    analyseur.add_argument("--ref-source", default=REF_SOURCE)
    analyseur.add_argument("--installer-circuit", action="store_true")
    analyseur.add_argument("--brouillon", action="store_true")
    publier(analyseur.parse_args())
