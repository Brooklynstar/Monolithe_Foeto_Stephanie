# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Tests portables du code d’amorçage, avec simulation des exécutions Windows."""
from argparse import ArgumentTypeError
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'hub' / 'app'))
import lancer_windows as lanceur


class LanceurWindows(unittest.TestCase):
    def test_base_explicite_unicode_et_chemin_invalide(self):
        with TemporaryDirectory() as temporaire:
            racine = Path(temporaire) / 'Monolithe Bordeaux'
            app = racine / 'hub' / 'app'
            app.mkdir(parents=True)
            self.assertEqual(lanceur.choisir_base(app), app.parent)
            base = racine / 'Base de recette É'
            base.mkdir()
            (base / 'hub.sqlite').touch()
            config = racine / 'base_locale.txt'
            config.write_text(str(base) + '\n', encoding='utf-8-sig')
            self.assertEqual(lanceur.choisir_base(app), base)
            config.write_text('Base de recette É\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'chemin absolu'):
                lanceur.choisir_base(app)

    def test_port_occupe_et_port_invalide(self):
        for valeur in ('0', '65536', 'texte'):
            with self.subTest(valeur=valeur), self.assertRaises(ArgumentTypeError):
                lanceur.port_tcp(valeur)
        self.assertEqual(lanceur.port_tcp('5005'), 5005)
        with socket.socket() as sonde:
            sonde.bind((lanceur.HOTE, 0))
            sonde.listen()
            with self.assertRaisesRegex(OSError, 'déjà occupé ou réservé'):
                lanceur.verifier_port(sonde.getsockname()[1])

    def test_amorcage_hors_ligne_et_reutilisation(self):
        with TemporaryDirectory() as temporaire:
            app = Path(temporaire) / 'Application É'
            roues = app / 'python' / 'wheels'
            roues.mkdir(parents=True)
            (app / 'requirements.txt').write_text('Flask>=3.1,<4\nPillow>=11,<13\n', encoding='ascii')
            mac = app / '.venv'
            mac.mkdir()
            temoin_mac = mac / 'temoin'
            temoin_mac.write_text('macOS', encoding='ascii')
            python = app / '.venv-windows' / 'Scripts' / 'python.exe'

            def creer(dossier):
                self.assertEqual(dossier, python.parents[1])
                python.parent.mkdir(parents=True)
                python.touch()
                (dossier / 'pyvenv.cfg').touch()

            with patch.object(lanceur.venv, 'EnvBuilder') as venv, patch.object(lanceur.subprocess, 'run') as run:
                venv.return_value.create.side_effect = creer
                run.return_value.returncode = 0
                with self.assertRaisesRegex(ValueError, 'Dépendances locales absentes'):
                    lanceur.preparer_python(app)
                (roues / 'factice.whl').touch()
                with patch.dict(lanceur.os.environ, {'PIP_INDEX_URL': 'https://example.invalid/'}):
                    self.assertEqual(lanceur.preparer_python(app), python)
                installation = next(c for c in run.call_args_list if 'install' in c.args[0])
                self.assertIn('--no-index', installation.args[0])
                self.assertIn('--only-binary=:all:', installation.args[0])
                self.assertIn(str(roues), installation.args[0])
                self.assertNotIn('PIP_INDEX_URL', installation.kwargs['env'])
                self.assertEqual(installation.kwargs['env']['PIP_CONFIG_FILE'], lanceur.os.devnull)
                run.reset_mock()
                self.assertEqual(lanceur.preparer_python(app), python)
                self.assertFalse(any('install' in c.args[0] for c in run.call_args_list))
                venv.assert_called_once_with(with_pip=True)
            self.assertEqual(temoin_mac.read_text(encoding='ascii'), 'macOS')
