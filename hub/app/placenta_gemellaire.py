# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Compte rendu du module gémellaire, à partir de la configuration active."""
import placenta_immunohistochimie
import placenta_liaison
import placenta_redaction as redaction
from ingest import TYPE_PLACENTA_ISOLE

CONFIGURATIONS = {
    'bcba_separes': 'Grossesse gémellaire bichoriale biamniotique à placentas séparés.',
    'bcba_fusionnes': 'Placenta gémellaire bichorial biamniotique à placentas fusionnés.',
    'mcba': 'Grossesse gémellaire monochoriale biamniotique.',
    'mcma': 'Grossesse gémellaire monochoriale monoamniotique.',
}

def bloc(doc, cle):
    valeur = doc.get(cle)
    return valeur if isinstance(valeur, dict) else {}


def mesurer(doc, cle, maximum=None):
    valeur = placenta_liaison.nombre(doc.get(cle))
    if valeur is None or valeur < 0 or (maximum is not None and valeur > maximum):
        return ''
    return format(valeur, '.15g').replace('.', ',')


def mesures_ensemble(ensemble):
    poids, longueur, largeur, epaisseur = (
        mesurer(ensemble, cle) for cle in ('poids', 'longueur', 'largeur', 'epaisseur')
    )
    elements = []
    if poids:
        elements.append(f'pèse {poids} g')
    dimensions = [f'{v} cm {suffixe}' for v, suffixe in
                  ((longueur, 'de longueur'), (largeur, 'de largeur'), (epaisseur, 'd’épaisseur')) if v]
    if dimensions:
        elements.append('mesure ' + redaction.liste(dimensions))
    return [redaction.phrase('L’ensemble placentaire ' + redaction.liste(elements))] if elements else []


def fusion_clinique(doc, administratif):
    clinique = placenta_liaison.clinique_placenta(doc, administratif, edition_locale=True)
    local = bloc(doc, 'renseignements_cliniques')
    antecedents = bloc(clinique, 'atcd_obs')
    fcs_local = bloc(local, 'atcd_obs').get('fcs')
    if antecedents.get('fcs') == 'autre' and fcs_local is not None:
        antecedents['fcs'] = fcs_local
    return clinique


def compte_rendu(doc, administratif=None):
    configuration = doc.get('configuration')
    if not isinstance(configuration, str) or configuration not in CONFIGURATIONS:
        return None
    separes = configuration == 'bcba_separes'
    saisie = bloc(bloc(doc, 'configurations'), configuration)
    clinique = fusion_clinique(doc, administratif)
    if 'terme_sa' not in clinique['issue']:
        termes = {placenta_liaison.nombre(bloc(saisie, f'placenta_{n}').get('terme_sa')) for n in (1, 2)}
        termes.discard(None)
        if len(termes) == 1:
            clinique['issue']['terme_sa'] = termes.pop()
    resultat = {'configuration': configuration, 'ensemble': [], 'placentas': [], 'conclusion': [],
                'clinique': clinique, 'renseignements_cliniques':
                    placenta_liaison.renseignements_cliniques(
                        clinique, gemellaire=True, bcba_separes=True,
                        placenta_isole=doc.get('type_examen') == TYPE_PLACENTA_ISOLE)}
    monochorial = configuration in ('mcba', 'mcma')
    fusionnes = configuration == 'bcba_fusionnes'
    commune = bloc(saisie, 'macroscopie_commune')
    total_documente = False
    if separes or fusionnes:
        if 'releve_inclusion_blocs' in commune:
            nombre_blocs = placenta_liaison.nombre(commune['releve_inclusion_blocs'])
        else:
            anciens = [
                placenta_liaison.nombre(
                    bloc(bloc(saisie, f'placenta_{numero}'), 'macroscopie').get('releve_inclusion_blocs')
                )
                for numero in (1, 2)
            ]
            nombre_blocs = sum(anciens) if all(v is not None and v > 0 and v.is_integer() for v in anciens) else None
        if nombre_blocs is not None and nombre_blocs > 0 and nombre_blocs.is_integer():
            total_documente = True
            unite = 'bloc' if nombre_blocs == 1 else 'blocs'
            resultat['echantillonnage'] = f'Nombre total de blocs : {int(nombre_blocs)} {unite}.'
    if fusionnes:
        ensemble = bloc(saisie, 'ensemble')
        resultat['ensemble'] = mesures_ensemble(ensemble)
        distance = mesurer(ensemble, 'distance')
        if distance:
            resultat['distance'] = f'Les deux insertions des cordons sont distantes de {distance} cm.'
    rapport_entites = []
    if monochorial:
        masse = bloc(saisie, 'masse_commune')
        rapport_entites.append(('Masse placentaire commune', masse))
        for numero in (1, 2):
            cordon = bloc(saisie, f'placenta_{numero}')
            # Les données historiques restent en archive. Seuls les champs de
            # cordon sont attribuables à ces deux entités dans le modèle commun.
            macro_cordon = {k: v for k, v in bloc(cordon, 'macroscopie').items()
                            if k in ('macro_07', 'macro_08') or k.startswith(('releve_cordon_', 'reperage_cordon'))
                            or k == 'releve_remarques_cordon'}
            micro_cordon = {k: v for k, v in bloc(cordon, 'microscopie').items() if k == 'micro_03'}
            rapport_entites.append((f'Cordon du jumeau {numero}', {'macroscopie': macro_cordon,
                                                                  'microscopie': micro_cordon}))
    else:
        rapport_entites = [('', bloc(saisie, cle)) for cle in ('placenta_1', 'placenta_2')]

    for titre, placenta in rapport_entites:
        valeurs_macro = bloc(placenta, 'macroscopie')
        valeurs_micro = bloc(placenta, 'microscopie')
        if total_documente and 'releve_inclusion_blocs' in valeurs_macro:
            valeurs_macro = {k: v for k, v in valeurs_macro.items() if k != 'releve_inclusion_blocs'}
        conditions = placenta.get('conditions_masse')
        macro = redaction.macroscopie(valeurs_macro, '', placenta_liaison.nombre, bcba_separes=True)
        macro.extend(redaction.conditions_et_percentile(
            conditions, valeurs_macro.get('macro_02'), placenta.get('percentile_automatique')))
        if fusionnes and (pourcentage := mesurer(valeurs_macro, 'pourcentage', maximum=100)):
            macro.append(f'Ce placenta représente {pourcentage} % de la galette placentaire.')
        micro = redaction.microscopie(valeurs_micro, placenta_liaison.OPTIONS, placenta_liaison.nombre)
        if fusionnes and valeurs_micro.get('membrane_bichoriale') is True:
            micro.insert(0, 'La membrane est de type bichorial.')
        rapport = {'titre': titre, 'macroscopie': macro, 'microscopie': micro,
                   'immunohistochimie': placenta_immunohistochimie.compte_rendu(valeurs_micro.get('immunohistochimie'))}
        resultat['placentas'].append(rapport)
    resultat['conclusion'] = [CONFIGURATIONS[configuration]]
    if not monochorial:
        resultat['conclusion'].extend(redaction.conclusion_structuree(
            bloc(saisie, 'conclusion'), placenta_liaison.OPTIONS['conclusion_01']))
    return resultat
