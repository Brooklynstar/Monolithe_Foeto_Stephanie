# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Compte rendu du module gémellaire, à partir de la configuration active."""
import placenta_immunohistochimie
import placenta_liaison
import placenta_redaction as redaction

CONFIGURATIONS = {
    'bcba_separes': 'Grossesse gémellaire bichoriale biamniotique à placentas séparés.',
    'bcba_fusionnes': 'Placenta gémellaire bichorial biamniotique à placentas fusionnés.',
    'mcba': None,
    'mcma': None,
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


def phrases_conclusion(valeurs):
    choix = redaction.choix_bruts(valeurs.get('conclusion_01'))
    options = placenta_liaison.OPTIONS['conclusion_01']
    # Rattacher les précisions au diagnostic correspondant s’il a été coché.
    groupes = {
        4: (5, 6, 7),
        8: (9, 10),
        12: (13, 14),
        20: (21, 22, 23, 24),
    }
    resultats = {}
    for parent, indices in groupes.items():
        details = [options[i] for i in indices if options[i] in choix]
        libelle = options[parent]
        if libelle in choix and details:
            phrase = redaction.conclusion({'conclusion_01': libelle})[0].rstrip('.')
            resultats[libelle] = redaction.phrase(phrase + ' (' + redaction.liste(details) + ')')
            choix = [v for v in choix if v not in details]
    lignes = []
    for v in choix:
        if v in resultats:
            lignes.append(resultats[v])
        elif v == options[16]:
            lignes.append('Il n’est pas observé de réponse inflammatoire fœtale.')
        elif v in options[17:20]:
            observation = redaction.libelle(v).removeprefix('avec ')
            lignes.append(redaction.phrase('On observe une ' + observation))
        elif any(v == options[i] for indices in groupes.values() for i in indices):
            lignes.append(redaction.phrase('La qualification retenue est « ' + redaction.libelle(v) + ' »'))
        else:
            lignes.extend(redaction.conclusion({'conclusion_01': v}))
    return lignes


def fusion_clinique(doc, administratif):
    clinique = placenta_liaison.clinique_placenta(doc, administratif)
    local = bloc(doc, 'renseignements_cliniques')
    maternel = bloc(clinique, 'atcd_mat')
    risques = bloc(maternel, 'fdr')
    risques.update({cle: valeur for cle, valeur in bloc(bloc(local, 'atcd_mat'), 'fdr').items()
                    if isinstance(valeur, bool)})
    if risques:
        maternel['fdr'] = risques
        clinique['atcd_mat'] = maternel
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
                    placenta_liaison.renseignements_cliniques(clinique, gemellaire=True, bcba_separes=separes)}
    if CONFIGURATIONS[configuration] is None:
        return resultat

    fusionnes = configuration == 'bcba_fusionnes'
    commune = bloc(saisie, 'macroscopie_commune')
    total_documente = False
    if separes:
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
    for cle in ('placenta_1', 'placenta_2'):
        placenta = bloc(saisie, cle)
        valeurs_macro = bloc(placenta, 'macroscopie')
        valeurs_micro = bloc(placenta, 'microscopie')
        if total_documente and 'releve_inclusion_blocs' in valeurs_macro:
            valeurs_macro = {k: v for k, v in valeurs_macro.items() if k != 'releve_inclusion_blocs'}
        macro = redaction.macroscopie(valeurs_macro, '', placenta_liaison.nombre, bcba_separes=separes)
        conditions = {'fraiche_paree': 'Pièce fraîche parée.', 'fixe': 'Pièce fixée.'}
        if condition := conditions.get(placenta.get('conditions_masse')):
            macro.append(f'Conditions de pesée : {condition}')
        percentile = valeurs_macro.get('macro_02')
        if placenta.get('percentile_automatique') is not True and isinstance(percentile, str) and percentile.strip():
            macro.append(redaction.phrase('Percentile placentaire renseigné : ' + percentile.strip()))
        if separes:
            reperage = valeurs_macro.get('reperage_cordon')
            if reperage in ('Repéré par un clamp', 'Repéré par deux clamps', 'Non repéré'):
                macro.append('Cordon ombilical — ' + reperage.lower() + '.')
            detail = placenta_liaison.texte_clinique(valeurs_macro.get('reperage_cordon_autre'))
            if detail:
                macro.append(redaction.phrase('Repérage du cordon : ' + detail))
        if fusionnes and (pourcentage := mesurer(valeurs_macro, 'pourcentage', maximum=100)):
            macro.append(f'Ce placenta représente {pourcentage} % de la galette placentaire.')
        micro = redaction.microscopie(valeurs_micro, placenta_liaison.OPTIONS, placenta_liaison.nombre)
        if fusionnes and valeurs_micro.get('membrane_bichoriale') is True:
            micro.insert(0, 'La membrane est de type bichorial.')
        rapport = {'macroscopie': macro, 'microscopie': micro}
        if separes:
            rapport['immunohistochimie'] = placenta_immunohistochimie.compte_rendu(valeurs_micro.get('immunohistochimie'))
        resultat['placentas'].append(rapport)
    resultat['conclusion'] = [CONFIGURATIONS[configuration], *phrases_conclusion(bloc(saisie, 'conclusion'))]
    return resultat
