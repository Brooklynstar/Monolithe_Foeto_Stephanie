# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Compte rendu du module gémellaire, à partir de la configuration active."""
import placenta_immunohistochimie
import placenta_liaison
import placenta_redaction as redaction
import percentiles_placenta
from ingest import TYPE_PLACENTA_ISOLE

CONFIGURATIONS = {
    'bcba_separes': 'Grossesse gémellaire bichoriale biamniotique à placentas séparés.',
    'bcba_fusionnes': 'Grossesse gémellaire bicoriale biamniotique à placenta fusionné.',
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


METHODE_MICROSCOPIQUE = (
    'Méthode d’analyse : coloration des coupes suivant la technique HES. '
    'Coupes réalisées à partir de prélèvements fixés au formol tamponné à 10 %, '
    'déshydratés puis inclus en paraffine.'
)
TROPHICITE = ('Masse placentaire hypotrophique', 'Masse placentaire eutrophique',
              'Masse placentaire hypertrophique')
MEMBRANES_INTERAMNIOTIQUES = {
    'bcba_fusionnes': 'Deux amnios, avec interposition de chorion (grossesse bicoriale biamniotique).',
    'mcba': 'Deux amnios, sans interposition de chorion (grossesse monochoriale biamniotique).',
    'mcma': 'Absence de membrane interamniotique.',
}


def texte_libre(valeur):
    return valeur.strip() if isinstance(valeur, str) else ''


def macro_par_rubrique(macro):
    return dict(redaction.macroscopie_sections(macro, '', placenta_liaison.nombre,
                                              modele_word=False, bcba_separes=True))


def macroscopie_commune(saisie, configuration, clinique):
    masse = bloc(saisie, 'masse_commune')
    macro = dict(bloc(masse, 'macroscopie'))
    ancien = bloc(saisie, 'ensemble')
    for cle, historique in (('macro_01', 'poids'), ('macro_03', 'longueur'),
                            ('macro_04', 'largeur'), ('macro_05', 'epaisseur')):
        if historique in ancien:
            macro.setdefault(cle, ancien[historique])
    groupes_masse = macro_par_rubrique(macro)
    galette = groupes_masse.get('Galette placentaire', [])
    if reception := texte_libre(macro.get('reception')):
        galette.append(redaction.phrase('Conditions de réception : ' + reception))
    conditions = masse.get('conditions_masse')
    galette.extend(redaction.conditions_et_percentile(conditions, None, False))
    terme, _ = placenta_liaison.terme_clinique(clinique)
    pinar = percentiles_placenta.position_masse_gemellaire(
        configuration, terme, placenta_liaison.nombre(macro.get('macro_01')), conditions)
    if position := pinar.get('position'):
        galette.append(f'Position du poids placentaire total selon Pinar (1996) : {position}.')
    territoires = [bloc(bloc(saisie, f'placenta_{n}'), 'macroscopie') for n in (1, 2)]
    groupes_territoires = [macro_par_rubrique(territoire) for territoire in territoires]
    groupes = [('Masse placentaire commune', galette)]
    for numero, territoire in enumerate(territoires, 1):
        mesures = {cle: territoire.get(cle) for cle in ('macro_01', 'macro_03', 'macro_04', 'macro_05')}
        lignes = dict(redaction.macroscopie_sections(
            mesures, '', placenta_liaison.nombre, modele_word=False,
            sujet_mesures=f'Le territoire du jumeau {numero}')).get('Galette placentaire', [])
        if pourcentage := mesurer(territoire, 'pourcentage', maximum=100):
            lignes.append(f'Ce territoire représente {pourcentage} % de la galette placentaire.')
        groupes.append((f'Territoire jumeau {numero}', lignes))
    groupes.append(('Membranes', groupes_masse.get('Membranes', [])))
    groupes.extend((f'Cordon J{n}', rubriques.get('Cordon', [])) for n, rubriques in enumerate(groupes_territoires, 1))
    if distance := mesurer(ancien, 'distance'):
        groupes.append(('', [f'Les deux insertions des cordons sont distantes de {distance} cm.']))
    groupes.extend((titre, groupes_masse.get(titre, [])) for titre in ('Plaque choriale', 'Plaque basale'))
    for numero, rubriques in enumerate(groupes_territoires, 1):
        lignes = [ligne for titre in ('Tranches de section', 'NIDF', 'Remarques') for ligne in rubriques.get(titre, ())]
        groupes.append((f'Tranches de section en regard de J{numero}', lignes))
    return [(titre, lignes) for titre, lignes in groupes if lignes]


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
    resultat = {'configuration': configuration, 'placentas': [], 'clinique': clinique,
                'renseignements_cliniques': placenta_liaison.renseignements_cliniques(
                    clinique, gemellaire=True, bcba_separes=True,
                    placenta_isole=doc.get('type_examen') == TYPE_PLACENTA_ISOLE)}
    placentas = [bloc(saisie, cle) for cle in ('placenta_1', 'placenta_2')]
    commune = bloc(saisie, 'macroscopie_commune')
    masse_historique = bloc(saisie, 'masse_commune')
    if 'releve_inclusion_blocs' in commune:
        nombre_blocs = placenta_liaison.nombre(commune['releve_inclusion_blocs'])
    elif 'releve_inclusion_blocs' in bloc(masse_historique, 'macroscopie'):
        nombre_blocs = placenta_liaison.nombre(masse_historique['macroscopie']['releve_inclusion_blocs'])
    else:
        anciens = [placenta_liaison.nombre(bloc(p, 'macroscopie').get('releve_inclusion_blocs')) for p in placentas]
        nombre_blocs = sum(anciens) if all(v is not None and v > 0 and v.is_integer() for v in anciens) else None
    if nombre_blocs is not None and nombre_blocs > 0 and nombre_blocs.is_integer():
        unite = 'bloc' if nombre_blocs == 1 else 'blocs'
        if separes:
            resultat['echantillonnage'] = f'Nombre total de blocs : {int(nombre_blocs)} {unite}.'
        else:
            resultat['echantillonnage'] = (f'Le prélèvement a été échantillonné en '
                                           f'{int(nombre_blocs)} {unite} après fixation.')
    if not separes:
        resultat['macroscopie_commune'] = macroscopie_commune(saisie, configuration, clinique)
        resultat['methode_microscopique'] = METHODE_MICROSCOPIQUE
        resultat['membrane_interamniotique'] = texte_libre(saisie.get('membrane_interamniotique'))
        if ('membrane_interamniotique' not in saisie and configuration == 'bcba_fusionnes'
                and any(bloc(p, 'microscopie').get('membrane_bichoriale') is True for p in placentas)):
            resultat['membrane_interamniotique'] = 'La membrane est de type bichorial.'

    for numero, placenta in enumerate(placentas, 1):
        valeurs_micro = bloc(placenta, 'microscopie')
        macro = []
        if separes:
            valeurs_macro = bloc(placenta, 'macroscopie')
            if resultat.get('echantillonnage'):
                valeurs_macro = {k: v for k, v in valeurs_macro.items() if k != 'releve_inclusion_blocs'}
            macro = redaction.macroscopie(valeurs_macro, '', placenta_liaison.nombre, bcba_separes=True)
            macro.extend(redaction.conditions_et_percentile(placenta.get('conditions_masse'),
                         valeurs_macro.get('macro_02'), placenta.get('percentile_automatique')))
        micro = redaction.microscopie(valeurs_micro, placenta_liaison.OPTIONS, placenta_liaison.nombre)
        resultat['placentas'].append({
            'titre': f'Jumeau {numero}', 'macroscopie': macro, 'microscopie': micro,
            'immunohistochimie': placenta_immunohistochimie.compte_rendu(valeurs_micro.get('immunohistochimie')),
        })
    if not separes:
        valeurs_micro = bloc(masse_historique, 'microscopie')
        if valeurs_micro:
            resultat['placentas'].append({
                'titre': 'Masse commune — microscopie antérieure', 'macroscopie': [],
                'microscopie': redaction.microscopie(valeurs_micro, placenta_liaison.OPTIONS, placenta_liaison.nombre),
                'immunohistochimie': placenta_immunohistochimie.compte_rendu(valeurs_micro.get('immunohistochimie')),
            })
    resultat['conclusion'] = [CONFIGURATIONS[configuration]]
    conclusions = bloc(saisie, 'conclusions')
    if not separes and conclusions.get('masse') in TROPHICITE:
        resultat['conclusion'].append(redaction.phrase(conclusions['masse']))
    options = placenta_liaison.OPTIONS['conclusion_01']
    resultat['conclusions'] = []
    for numero in (1, 2):
        champs = bloc(conclusions, f'j{numero}')
        lignes = redaction.conclusion_structuree(champs, options)
        if (autre := champs.get('autre')) and isinstance(autre, str) and autre.strip():
            lignes.append(f'Autre : {autre.strip()}')
        if lignes:
            resultat['conclusions'].append((f'Conclusion jumeau {numero}', lignes))
    if (globale := conclusions.get('globale')) and isinstance(globale, str) and globale.strip():
        resultat['conclusions'].append(('Conclusion globale', [globale.strip()]))
    return resultat
