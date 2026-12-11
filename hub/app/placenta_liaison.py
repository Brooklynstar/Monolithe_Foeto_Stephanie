# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Mesures communes aux deux trames : versions historiques et sauvegarde atomique."""
import copy
import datetime as dt
import json
import math
import re
from pathlib import Path

import ingest
import percentiles_placenta as pp
import placenta_immunohistochimie
import placenta_redaction

PARTAGES = {'macro_01': ('paree', 'masse'), 'macro_03': ('galette', 'grand_axe'),
            'macro_04': ('galette', 'petit_axe'), 'macro_05': ('galette', 'epaisseur')}
DEFINITION = json.loads((Path(__file__).resolve().parent / 'placenta_formulaire.json').read_text(encoding='utf-8'))
LIBELLES = {c['id']: c['label'] for s in DEFINITION for c in s['champs']}


class Conflit(ingest.Refus):
    pass


def nombre(v):
    if isinstance(v, bool) or v is None:
        return None
    t = str(v).strip().replace(',', '.')
    if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)', t):
        return None
    n = float(t)
    return n if math.isfinite(n) else None


def renseigne(valeur):
    if isinstance(valeur, str):
        return bool(valeur.strip()) and valeur != 'err'
    if isinstance(valeur, dict):
        return any(renseigne(v) for v in valeur.values())
    if isinstance(valeur, list):
        return any(renseigne(v) for v in valeur)
    return valeur is not None


def fusion_clinique(prioritaire, secondaire, *, conserver_vides=False):
    fusion = dict(secondaire) if isinstance(secondaire, dict) else {}
    if isinstance(prioritaire, dict):
        for cle, valeur in prioritaire.items():
            if isinstance(valeur, dict):
                fusion[cle] = fusion_clinique(valeur, fusion.get(cle), conserver_vides=conserver_vides)
            elif conserver_vides or renseigne(valeur):
                fusion[cle] = valeur
    return fusion


def clinique_placenta(doc, administratif, *, edition_locale=False):
    local = doc.get('renseignements_cliniques')
    local = dict(local) if isinstance(local, dict) else {}
    isole = doc.get('type_examen') == ingest.TYPE_PLACENTA_ISOLE
    issue = fusion_clinique({}, local.get('issue'))
    issue_admin = (administratif or {}).get('issue') or {}
    if 'terme_sa' not in issue and (not isole or not renseigne(issue_admin.get('terme_sa'))) and renseigne(doc.get('terme_sa')):
        issue['terme_sa'] = doc['terme_sa']
    if 'terme_j' not in issue and (not isole or not renseigne(issue_admin.get('terme_j'))) and renseigne(champs(doc).get('releve_terme_jours')):
        issue['terme_j'] = champs(doc)['releve_terme_jours']
    local['issue'] = issue
    if isole:
        # L'ancien administratif fournit les valeurs encore absentes du formulaire placentaire.
        return fusion_clinique(local, administratif, conserver_vides=True)
    clinique = fusion_clinique(administratif, local)
    if edition_locale or doc.get('trame_placenta_commune') is True:
        maternel = local.get('atcd_mat') or {}
        antecedents = local.get('atcd_obs') or {}
        grossesse = local.get('grossesse') or {}
        for section, cle, valeurs in (
            ('atcd_mat', 'fdr', maternel.get('fdr')),
            ('atcd_obs', 'facteurs_precedents', antecedents.get('facteurs_precedents')),
            ('grossesse', 'facteurs', grossesse.get('facteurs')),
        ):
            if not isinstance(valeurs, dict):
                continue
            saisies = {k: v for k, v in valeurs.items() if isinstance(v, bool)}
            if saisies:
                clinique.setdefault(section, {}).setdefault(cle, {}).update(saisies)
        if isinstance(maternel.get('fdr_autre_detail'), str):
            clinique.setdefault('atcd_mat', {})['fdr_autre_detail'] = maternel['fdr_autre_detail']
    return clinique


def terme_clinique(clinique):
    issue = clinique.get('issue') or {}
    terme = nombre(issue.get('terme_sa'))
    jours = nombre(issue.get('terme_j'))
    return (int(terme) if terme is not None and terme.is_integer() else None,
            int(jours) if jours is not None and jours.is_integer() and 0 <= jours <= 6 else None)


def champs(doc):
    return {k: v for s in doc.get('sections') or [] for k, v in (s.get('champs') or {}).items()}


def poser(doc, section, cle, valeur):
    bloc = next((s for s in doc.setdefault('sections', []) if s.get('id') == section), None)
    if bloc is None:
        bloc = {'id': section, 'champs': {}}
        doc['sections'].append(bloc)
    bloc.setdefault('champs', {})[cle] = valeur


def courantes(cx, numero):
    return {r['module']: dict(r) for r in cx.execute(
        "SELECT id,module,donnees_json,archive FROM saisies WHERE dossier=? AND courant=1 AND module IN ('administratif','placenta','macro_placenta')", (numero,))}


def contexte(cx, numero):
    lignes = courantes(cx, numero)
    docs = {k: json.loads(v['donnees_json']) for k, v in lignes.items()}
    macro, placenta = docs.get('macro_placenta', {}), docs.get('placenta', {})
    m, p = champs(macro), champs(placenta)
    valeurs = {cle: m[nom] for cle, (_, nom) in PARTAGES.items() if m.get(nom) is not None}
    divergences = [{'id': cle, 'label': LIBELLES[cle], 'placenta': p[cle], 'macro_placenta': valeurs[cle]}
                   for cle in valeurs if p.get(cle) not in (None, '') and nombre(p[cle]) != nombre(valeurs[cle])]
    issue = docs.get('administratif', {}).get('issue') or {}
    return {'versions': {k: lignes[k]['id'] if k in lignes else None for k in ('administratif', 'placenta', 'macro_placenta')},
            'valeurs': valeurs, 'divergences': divergences,
            'reference_poids': pp.BIBLIO_REDLINE,
            'terme_sa': issue.get('terme_sa'),
            'conditions_masse': pp.conditions_document(macro) if macro else 'non_documentees'}


def resultat(cx, numero, doc):
    r = cx.execute("SELECT donnees_json FROM saisies WHERE dossier=? AND module='administratif' AND courant=1", (numero,)).fetchone()
    sa, _ = terme_clinique(clinique_placenta(doc, json.loads(r[0]) if r else {}))
    return pp.calculer(sa, nombre(champs(doc).get('macro_01')), doc.get('conditions_masse', 'non_documentees'))


def original(racine, ligne):
    # Reprendre l'archive pour préserver aussi les clichés et leurs métadonnées.
    fichier = racine / ligne['archive']
    doc = json.loads(ligne['donnees_json'])
    if fichier.exists():
        return json.loads(fichier.read_text(encoding='utf-8-sig'))
    if doc.get('photos'):
        raise ingest.Refus('Archive Macro placenta introuvable : sauvegarde interrompue pour préserver les clichés.')
    return doc


def enregistrer(cx, racine, document):
    """Appelé dans une seule transaction ; ne crée jamais de Macro placenta vide."""
    doc = copy.deepcopy(document)
    numero, module = doc['dossier'], doc['module']
    avant = courantes(cx, numero)
    attendu = doc.pop('liaison_versions', None)
    if attendu is not None and attendu != contexte(cx, numero)['versions']:
        raise Conflit('Le dossier a changé dans un autre onglet. Relire depuis le hub avant d’enregistrer ; aucune valeur n’a été remplacée.')
    autres = []
    if module == 'placenta':
        doc['resultats_placentaires'] = resultat(cx, numero, doc)
        if doc.get('percentile_automatique') is True:
            poser(doc, 'macroscopie', 'macro_02', pp.libelle_percentile(doc['resultats_placentaires']) or '')
        if 'macro_placenta' in avant:
            macro = original(racine, avant['macro_placenta'])
            modifie = False
            actuels = champs(macro)
            for cle, (section, nom) in PARTAGES.items():
                v = nombre(champs(doc).get(cle))
                # Une réponse vide ou non numérique ne supprime pas une mesure existante.
                if v is not None and v != nombre(actuels.get(nom)):
                    poser(macro, section, nom, v)
                    modifie = True
            if doc.get('conditions_masse') and doc['conditions_masse'] != pp.conditions_document(macro):
                macro['conditions_masse'] = doc['conditions_masse']
                modifie = True
            if modifie:
                macro['resultats_placentaires'] = pp.document(macro, doc['resultats_placentaires']['terme_sa'])
                autres.append(macro)
    elif module == 'macro_placenta' and 'placenta' in avant:
        placenta = original(racine, avant['placenta'])
        ancien = copy.deepcopy(placenta)
        m = champs(doc)
        for cle, (_, nom) in PARTAGES.items():
            if nombre(m.get(nom)) is not None:
                poser(placenta, 'macroscopie', cle, str(m[nom]))
        placenta['conditions_masse'] = pp.conditions_document(doc)
        placenta['resultats_placentaires'] = resultat(cx, numero, placenta)
        if placenta.get('percentile_automatique') is True:
            poser(placenta, 'macroscopie', 'macro_02', pp.libelle_percentile(placenta['resultats_placentaires']) or '')
        if placenta != ancien:
            autres.append(placenta)
    for autre in autres:
        autre['operateur'] = doc.get('operateur')
        autre['exported_at'] = dt.datetime.now(dt.timezone.utc).isoformat()
        autre.pop('liaison_versions', None)
        b = json.dumps(autre, ensure_ascii=False).encode()
        ingest.ingerer(cx, racine, b, f"{numero}_{autre['module']}.json", provenance='poste')
    brut = json.dumps(doc, ensure_ascii=False).encode()
    etat, message, sid = ingest.ingerer(cx, racine, brut, f'{numero}_{module}.json', provenance='poste')
    if autres:
        message += ' — mesures communes mises à jour dans les deux modules'
    return etat, message, sid


OPTIONS = {c['id']: c['choix'] for s in DEFINITION for c in s['champs'] if c['choix']}


def texte_clinique(valeur):
    if not renseigne(valeur):
        return ''
    if isinstance(valeur, dict):
        a, m, j = (valeur.get(cle) for cle in ('annee', 'mois', 'jour'))
        if not a:
            return ''
        if not m:
            return str(a)
        return '/'.join([*(str(n).zfill(2) for n in (j, m) if n), str(a)])
    if isinstance(valeur, bool):
        return 'oui' if valeur else 'non'
    return str(valeur).strip()


def autre_risque_maternel(maternel):
    detail = texte_clinique(maternel.get('fdr_autre_detail'))
    return f'autre ({detail})' if detail else 'autre'


FACTEURS_GROSSESSE = {
    'hta': 'HTA', 'diabete_gestationnel': 'diabète gestationnel',
    'diabete_equilibre_regime': 'diabète gestationnel équilibré sous régime',
    'diabete_non_equilibre_regime': 'diabète gestationnel non équilibré sous régime',
    'diabete_insulinodependant': 'diabète gestationnel insulino-dépendant',
    'tabac': 'tabac', 'alcool': 'alcool',
}


def facteurs_grossesse(facteurs):
    if not isinstance(facteurs, dict):
        return ''
    return ', '.join(label for cle, label in FACTEURS_GROSSESSE.items() if facteurs.get(cle) is True)


def renseignements_cliniques(clinique, *, gemellaire=False, complement=False, bcba_separes=False, placenta_isole=False):
    """Le complément du CR complet reprend les champs absents de sa présentation habituelle."""
    resultats = []
    oui_non = {'true': 'oui', 'false': 'non', 'UNK': 'inconnue'}
    sexes = {'M': 'masculin', 'F': 'féminin', 'UNK': 'indéterminé', 'Ind.': 'indéterminé'}
    voies = {'VB': 'voie basse', 'VB_INSTR': 'voie basse instrumentale', 'CESARIENNE': 'césarienne',
             'ASPIRATION': 'aspiration / curetage', 'INCONNUE': 'inconnue'}
    issues = {'MFIU': 'mort fœtale', 'MF': 'mort fœtale', 'IMG': 'IMG', 'FCS': 'avortement spontané',
              'FCT': 'fausse couche tardive', 'MNN': 'mort néonatale', 'MPN': 'mort per-natale',
              'NAISSANCE_VIVANTE': 'naissance vivante', 'ISG': 'interruption sélective'}

    def option(v, options):
        return options.get(str(v), texte_clinique(v))

    def groupe(cle):
        valeur = clinique.get(cle)
        return valeur if isinstance(valeur, dict) else {}

    def donnees(source, champs):
        return [(label, texte_clinique(source.get(cle))) for cle, label in champs]

    def ajouter(titre, valeurs):
        elements = [f'{libelle} : {valeur}' if libelle else valeur for libelle, valeur in valeurs if valeur]
        if elements:
            ligne = ' ; '.join(elements)
            resultats.append(f"{titre} — {ligne}" + ('' if ligne[-1] in '.!?' else '.'))

    identite = groupe('identite')
    identifiants = (('nom_naiss', 'Nom de naissance'), ('ddn_mere', 'Naissance de la mère'),
                    ('prenom_foetus', 'Prénom fœtal'))
    ajouter('Identité', [
        *([] if complement else [('', ' '.join(filter(None, (texte_clinique(identite.get(cle))
                                                              for cle in ('prenom_mere', 'nom_mere')))))]),
        *donnees(identite, identifiants),
    ])
    circuit = groupe('circuit')
    ajouter('Circuit du prélèvement', donnees(circuit, (
        ('date_naissance', 'Naissance'), ('date_deces', 'Décès'), ('date_reception', 'Réception'),
        *(() if complement else (('date_examen', 'Examen'),)),
        ('medecin', 'Médecin demandeur'), ('service', 'Service'), ('ville_maternite', 'Maternité'),
    )))

    issue = groupe('issue')
    sa, jours = terme_clinique(clinique)
    terme = f'{sa} SA' if sa is not None else ''
    if terme and (jours or (gemellaire and jours is not None)):
        terme += f' + {jours} j'
    details = [
        ('Grossesse multiple', option(issue.get('multiple'), oui_non)),
    ]
    if not complement:
        details[:0] = [('Issue', option(issue.get('type_issue'), issues)), ('Terme', terme),
                       ('Indication', texte_clinique(issue.get('indication'))),
                       ('Voie', option(issue.get('voie'), voies))]
    if not gemellaire:
        poids = texte_clinique(issue.get('poids_naissance'))
        details.extend((('poids de naissance', f'{poids} g' if poids else ''),
                        ('sexe', option(issue.get('sexe'), sexes))))
    antecedents = groupe('atcd_obs')
    if placenta_isole:
        details.extend(donnees(antecedents, (
            ('gestite', 'Gestité'), ('parite', 'Parité'), ('fcf', 'Antécédents FCF'),
            ('fcs', 'Antécédents FCS'), ('ivg', 'Antécédents IVG'), ('autre', 'Autre'),
            ('fcs_detail', 'Précision FCS'),
        )))
    elif (gemellaire or bcba_separes) and not complement:
        details.extend(donnees(antecedents, (
            ('gestite', 'Gestité'), ('parite', 'Parité'),
            ('fcs', 'ATCD FCS' if bcba_separes else 'Antécédents de fausse couche'),
            ('ivg', 'ATCD IVG' if bcba_separes else 'Antécédents d’IVG'), ('autre', 'Autre'), ('fcs_detail', 'Précision FCS'),
        )))
    ajouter('Grossesse actuelle', details)
    if gemellaire:
        jumeaux = clinique.get('jumeaux')
        if isinstance(jumeaux, list):
            for numero, jumeau in enumerate(jumeaux[:2], 1):
                if isinstance(jumeau, dict):
                    poids = texte_clinique(jumeau.get('poids_naissance'))
                    ajouter(f'Jumeau {numero}', [('poids de naissance', f'{poids} g' if poids else ''),
                                                  ('sexe', option(jumeau.get('sexe'), sexes))])

    maternel = groupe('atcd_mat')
    details = donnees(maternel, (('profession_mere', 'Profession'),))
    if not complement:
        fdr = maternel.get('fdr') if isinstance(maternel.get('fdr'), dict) else {}
        risques = [libelle for cle, libelle in (('hta', 'HTA'), ('diabete', 'diabète'),
                                               ('tabac', 'tabac'), ('alcool', 'alcool'))
                   if fdr.get(cle) is True]
        if maternel.get('fdr_autre_detail') or (gemellaire and fdr.get('autre') is True):
            risques.append(autre_risque_maternel(maternel))
        details.extend([('Facteurs de risque', ', '.join(risques)),
                        ('Consanguinité', option(maternel.get('consanguinite'), oui_non)),
                        *donnees(maternel, (
                            ('groupe_sanguin', 'Groupe sanguin'), ('groupe_sanguin_detail', 'Précision sur le groupe sanguin'),
                            ('rhesus', 'Rhésus'), ('consanguinite_detail', 'Précision sur la consanguinité'),
                            ('fdr_commentaire', 'Commentaire'), ('atcd_medicaux', 'Antécédents'),
                            ('traitements', 'Traitements'),
                        ))])
    ajouter('Antécédents maternels', details)

    if not placenta_isole:
        if not gemellaire and not bcba_separes and not complement:
            ajouter('Grossesses précédentes', donnees(antecedents, (
                ('gestite', 'Gestité'), ('parite', 'Parité'), ('fcs', 'Antécédents FCS'), ('fcs_detail', 'Précision FCS'),
            )))
        grossesses = antecedents.get('grossesses')
        if isinstance(grossesses, list) and grossesses:
            for numero, precedente in enumerate(grossesses, 1):
                if not isinstance(precedente, dict):
                    continue
                details = [*donnees(precedente, (('date_debut', 'Début'), ('date_fin', 'Fin'))),
                           ('AMP', option(precedente.get('amp'), oui_non)),
                           ('Voie', option(precedente.get('voie'), voies))]
                for rang, foetus in enumerate(precedente.get('foetus') or [], 1):
                    if not isinstance(foetus, dict):
                        continue
                    faits = [texte_clinique(foetus.get('prenom')), option(foetus.get('sexe'), sexes),
                             option(foetus.get('issue'), issues), texte_clinique(foetus.get('terme')),
                             texte_clinique(foetus.get('date_deces')), texte_clinique(foetus.get('remarques'))]
                    details.append((f'Fœtus {rang}', ', '.join(filter(None, faits))))
                ajouter(f'Grossesse précédente {numero}', details)
        else:
            ajouter('Grossesses précédentes', donnees(antecedents, (('resume', ''),)))
        ajouter('Facteurs de risque des grossesses précédentes',
                [('', facteurs_grossesse(antecedents.get('facteurs_precedents')))])

    grossesse = groupe('grossesse')
    conception = {'SPONTANEE': 'spontanée', 'AMP': 'AMP'}
    amp = {'FIV': 'FIV', 'ICSI': 'FIV-ICSI', 'IIU': 'IIU', 'DON_OVO': 'don d’ovocyte',
           'DON_SPERME': 'don de sperme', 'STIM': 'stimulation simple'}
    facteurs = grossesse.get('facteurs')
    risques = facteurs_grossesse(facteurs)
    titre_facteurs = 'Facteurs de risque de la grossesse en cours'
    ajouter('Grossesse en cours', [
        ('Mode de conception', option(grossesse.get('mode_conception'), conception)),
        ('Technique', option(grossesse.get('amp_type'), amp)),
        *donnees(grossesse, (('lieu_suivi', 'Suivi'), ('autre', 'Autre'))),
        *([] if complement else donnees(grossesse, (
            ('ddg', 'Début'), ('risque_t21', 'Risque T21'), ('bhcg', 'β-hCG'), ('pappa', 'PAPP-A'),
            ('lcc', 'LCC'), ('cn', 'Clarté nucale'), ('histoire_clinique', 'Histoire'), ('contexte_clinique', 'Contexte'),
        ))),
        *([] if placenta_isole else [(titre_facteurs if gemellaire or bcba_separes else 'Facteurs', risques)]),
    ])
    if placenta_isole:
        autre = ''
        if isinstance(facteurs, dict) and facteurs.get('autre') is True:
            detail = texte_clinique(grossesse.get('facteurs_autre_detail'))
            autre = f'Autre : {detail}' if detail else 'Autre'
        ajouter(titre_facteurs, [('', risques), ('', autre)])
    return resultats


def compte_rendu(cx, numero, doc):
    if not doc:
        return None
    valeurs = champs(doc)
    comparaison = resultat(cx, numero, doc)
    conditions = doc.get('conditions_masse')
    commune = doc.get('trame_placenta_commune') is True
    macro = placenta_redaction.macroscopie_sections(
        valeurs, pp.libelle_percentile(comparaison), nombre, paree=not commune and conditions == 'fraiche_paree',
        z_brut=comparaison['z_brut'], modele_word=not commune, bcba_separes=commune)
    if commune:
        lignes_pesee = placenta_redaction.conditions_et_percentile(
            conditions, valeurs.get('macro_02'), doc.get('percentile_automatique'))
        if lignes_pesee:
            macro.append(('Conditions de pesée et percentile', lignes_pesee))
    micro = ([[ligne] for ligne in placenta_redaction.microscopie(valeurs, OPTIONS, nombre)] if commune
             else placenta_redaction.microscopie_paragraphes(valeurs, OPTIONS, nombre))
    ihc = placenta_immunohistochimie.compte_rendu(valeurs.get('immunohistochimie'))
    administratif = json.loads(courantes(cx, numero).get('administratif', {}).get('donnees_json') or '{}')
    clinique = clinique_placenta(doc, administratif)
    lignes_cliniques = renseignements_cliniques(
        clinique, bcba_separes=commune, placenta_isole=doc.get('type_examen') == ingest.TYPE_PLACENTA_ISOLE)
    sections = []
    if lignes_cliniques:
        sections.append({'titre': 'Renseignements cliniques', 'lignes': lignes_cliniques,
                         'paragraphes': lignes_cliniques})
    sections.extend([
        {'titre': 'Macroscopie', 'lignes': [ligne for _, lignes in macro for ligne in lignes],
         'paragraphes': [' '.join(lignes) for _, lignes in macro]},
        {'titre': 'Microscopie', 'lignes': [ligne for paragraphe in micro for ligne in paragraphe],
         'paragraphes': [' '.join(paragraphe) for paragraphe in micro]},
    ])
    if ihc:
        sections.append({'titre': 'Étude immunohistochimique', 'lignes': ihc, 'paragraphes': ihc})
    conclusion = (placenta_redaction.conclusion_structuree(valeurs, OPTIONS['conclusion_01']) if commune
                  else placenta_redaction.conclusion(valeurs))
    section_conclusion = {'titre': 'Conclusion', 'lignes': conclusion}
    if commune:
        section_conclusion['paragraphes'] = conclusion
    sections.append(section_conclusion)
    return {'sections': sections, 'clinique': clinique}
