# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Rédaction de l’étude immunohistochimique pour les comptes rendus placentaires."""
import json
from pathlib import Path

from placenta_redaction import liste, phrase

RESSOURCES = Path(__file__).resolve().parent / 'web' / 'placenta-immunohistochimie'
RESULTATS = {'positif': 'positif (+)', 'negatif': 'négatif (−)'}


def texte(valeur):
    return valeur.strip() if isinstance(valeur, str) else ''


def compte_rendu(etude):
    if not isinstance(etude, dict):
        return []
    lignes = []
    selection = []
    contextes = etude.get('contextes')
    detail = texte(etude.get('contexte_autre'))
    if isinstance(contextes, list) and contextes:
        libelles = json.loads((RESSOURCES / 'referentiel.json').read_text(encoding='utf-8'))['contextes']
        for code in dict.fromkeys(v for v in contextes if isinstance(v, str) and v in libelles):
            if code != 'autre' or not detail:
                selection.append(libelles[code])
    if detail:
        selection.append(f'Autre ({detail})')
    if selection:
        lignes.append(phrase('Contexte de l’étude — ' + liste(selection)))

    anticorps = etude.get('anticorps')
    if isinstance(anticorps, list):
        for entree in anticorps:
            if not isinstance(entree, dict) or not (nom := texte(entree.get('nom'))):
                continue
            resultat = RESULTATS.get(texte(entree.get('resultat')), '')
            precisions = texte(entree.get('precisions'))
            details = ' — '.join(filter(None, (resultat, precisions)))
            lignes.append(phrase(f'{nom} — {details}' if details else nom))
    return lignes
