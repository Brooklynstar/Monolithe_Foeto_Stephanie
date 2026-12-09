# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Amorçage Windows hors ligne. Le serveur commun reste responsable du navigateur."""
import argparse
import hashlib
import os
from pathlib import Path
import socket
import subprocess
import sys
import venv

APP = Path(__file__).resolve().parent
HOTE = '127.0.0.1'
NOM_VENV = '.venv-windows'


def port_tcp(valeur):
    try:
        port = int(valeur)
    except ValueError:
        port = 0
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError('indiquer un port TCP entre 1 et 65535')
    return port


def choisir_base(app):
    config = app.parents[1] / 'base_locale.txt'
    if not config.exists():
        return app.parent
    lignes = config.read_text(encoding='utf-8-sig').splitlines()
    valeur = lignes[0].strip() if lignes else ''
    base = Path(valeur)
    if not base.is_absolute() or not (base / 'hub.sqlite').is_file():
        raise ValueError(f'{config} doit contenir le chemin absolu d’une base existante avec hub.sqlite.')
    return base


def verifier_port(port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sonde:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                sonde.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sonde.bind((HOTE, port))
    except OSError as erreur:
        raise OSError(
            f'Impossible de réserver {HOTE}:{port}. Le port peut être déjà occupé ou réservé. '
            f'Vérifier si Monolithe est déjà ouvert. Détail système ({erreur}).'
        ) from erreur


def preparer_python(app):
    environnement = app / NOM_VENV
    python = environnement / 'Scripts' / 'python.exe'
    configuration = environnement / 'pyvenv.cfg'
    if not python.is_file() or not configuration.is_file():
        print(f'Création de l’environnement Windows dans {environnement}', flush=True)
        venv.EnvBuilder(with_pip=True).create(environnement)

    test = subprocess.run(
        [str(python), '-I', '-c',
         "import sys; sys.exit(sys.platform != 'win32' or sys.version_info < (3, 10) or sys.prefix == sys.base_prefix)"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if test.returncode:
        raise ValueError(
            f'Environnement Windows inutilisable dans {environnement}. '
            'Faire recréer ce dossier sur le poste avec le Python Windows validé par la DSI.'
        )

    exigences = app / 'requirements.txt'
    empreinte = hashlib.sha256(exigences.read_bytes()).hexdigest()
    temoin = environnement / 'requirements-sha256.txt'
    dependances = [str(python), '-I', '-c', 'import flask; from PIL import Image']
    if (temoin.is_file() and temoin.read_text(encoding='ascii').strip() == empreinte
            and subprocess.run(dependances, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL).returncode == 0):
        return python

    roues = app / 'python' / 'wheels'
    if not roues.is_dir() or not any(roues.glob('*.whl')):
        raise ValueError(f'Dépendances locales absentes. Déposer les roues Windows dans {roues}.')
    print(f'Installation hors ligne des dépendances depuis {roues}', flush=True)
    env = {cle: valeur for cle, valeur in os.environ.items() if not cle.upper().startswith('PIP_')}
    env['PIP_CONFIG_FILE'] = os.devnull
    pip = [str(python), '-I', '-m', 'pip', '--disable-pip-version-check']
    etapes = [
        [*pip, 'install', '--no-index', '--no-input', '--only-binary=:all:', '--find-links', str(roues),
         '-r', str(exigences)],
        [*pip, 'check'],
        dependances,
    ]
    for commande in etapes:
        if subprocess.run(commande, env=env).returncode:
            raise ValueError(
                'Installation hors ligne incomplète. Vérifier les roues pour la version et '
                'l’architecture de ce Python Windows, y compris les dépendances de Flask et Pillow.'
            )
    temoin.write_text(empreinte + '\n', encoding='ascii')
    return python


def main():
    analyseur = argparse.ArgumentParser(description='Lanceur local de Monolithe Bordeaux sous Windows')
    analyseur.add_argument('port', nargs='?', default=5005, type=port_tcp)
    args = analyseur.parse_args()
    if sys.platform != 'win32':
        analyseur.error('ce lanceur d’amorçage est réservé à Windows')
    try:
        base = choisir_base(APP)
        verifier_port(args.port)
        import msvcrt

        environnement = APP / NOM_VENV
        environnement.mkdir(exist_ok=True)
        with (environnement / 'installation.lock').open('a+b') as verrou:
            verrou.seek(0)
            try:
                msvcrt.locking(verrou.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as erreur:
                raise OSError('Une autre ouverture de Monolithe prépare déjà l’environnement Windows.') from erreur
            python = preparer_python(APP)
        return subprocess.call(
            [str(python), '-E', '-s', '-X', 'utf8', str(APP / 'serveur.py'), '--base', str(base), '--host', HOTE,
             '--port', str(args.port), '--ouvrir-navigateur'],
            cwd=APP,
        )
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, subprocess.SubprocessError) as erreur:
        print(f'Lancement impossible. {erreur}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
