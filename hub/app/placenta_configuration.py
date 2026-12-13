# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Reprise des données dont l'attribution reste certaine après un changement."""
from copy import deepcopy

import placenta_liaison


def module(configuration):
    return 'placenta' if configuration == 'singleton' else 'placenta_gemellaire'


def reprendre(doc, destination, precedente, choix):
    resultat = deepcopy(destination)
    clinique = deepcopy(doc.get('renseignements_cliniques') or {})
    if module(precedente) != module(choix):
        clinique.pop('jumeaux', None)
        # Le poids et le sexe d'un enfant ne désignent pas les mêmes entités.
        for cle in ('poids_naissance', 'sexe', 'multiple'):
            (clinique.get('issue') or {}).pop(cle, None)
        identite = clinique.get('identite') or {}
        for cle in ('prenom_foetus', 'ipp_fetus'):
            identite.pop(cle, None)
    if clinique:
        resultat['renseignements_cliniques'] = placenta_liaison.fusion_clinique(
            clinique, resultat.get('renseignements_cliniques'), conserver_vides=True)
    if choix == 'singleton':
        resultat.setdefault('sections', [])
        return resultat
    resultat['configuration'] = choix
    configurations = resultat.setdefault('configurations', {})
    if precedente == 'singleton':
        return resultat
    source = configurations.get(precedente) or {}
    transfert = {}
    meme_masse = 'bcba_separes' not in (precedente, choix)
    if meme_masse:
        masse = deepcopy(source.get('masse_commune') or {})
        masse.pop('microscopie', None)
        (masse.get('macroscopie') or {}).pop('macro_02', None)
        transfert['masse_commune'] = masse
        for cle in ('ensemble', 'macroscopie_commune'):
            if cle in source:
                transfert[cle] = source[cle]
    # Les cordons appartiennent au même jumeau dans toutes les configurations.
    # Les mesures d'un disque séparé ne décrivent pas un territoire fusionné.
    for numero in (1, 2):
        cle = f'placenta_{numero}'
        placenta = source.get(cle) or {}
        macro = {k: v for k, v in (placenta.get('macroscopie') or {}).items() if (
            (meme_masse and k not in ('macro_02', 'releve_inclusion_blocs')) or k in ('macro_07', 'macro_08')
            or k.startswith(('releve_cordon_', 'reperage_cordon', 'releve_remarques_cordon'))
        )}
        micro = {k: v for k, v in (placenta.get('microscopie') or {}).items() if k != 'membrane_bichoriale'}
        if macro or micro:
            transfert[cle] = {'macroscopie': macro, 'microscopie': micro}
        conclusion = ((source.get('conclusions') or {}).get(f'j{numero}') or {}).get('conclusion_01')
        if conclusion:
            transfert.setdefault('conclusions', {})[f'j{numero}'] = {'conclusion_01': conclusion}
    configurations[choix] = placenta_liaison.fusion_clinique(
        configurations.get(choix), transfert, conserver_vides=True)
    return resultat
