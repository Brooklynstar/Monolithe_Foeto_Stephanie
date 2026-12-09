# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Parcours Chrome des deux configurations BCBA sur une base isolée."""
from html import escape
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'hub/app'), str(ROOT / 'hub/outils')]
from importer_placenta_demo import importer
from serveur import creer_app


class PlacentaGemellaire(unittest.TestCase):
    def test_bcba_navigation_reouverture_et_compte_rendu(self):
        with TemporaryDirectory(prefix='placenta-gemellaire-') as temporaire:
            base = Path(temporaire)
            importer(base)
            serveur = make_server('127.0.0.1', 0, creer_app(base, ROOT))
            thread = Thread(target=serveur.serve_forever, daemon=True)
            thread.start()
            try:
                self.verifier(f'http://127.0.0.1:{serveur.server_port}')
            finally:
                serveur.shutdown()
                thread.join()
                serveur.server_close()

    def test_reprise_d_un_dossier_anterieur(self):
        with TemporaryDirectory(prefix='placenta-gemellaire-ancien-') as temporaire:
            base = Path(temporaire)
            importer(base)
            client = creer_app(base, ROOT).test_client()
            numero = 'DEMO-BCBA-ANCIEN'
            commun = {'dossier': numero, 'operateur': 'TEST'}
            admin = {**commun, 'module': 'administratif', 'schema_version': '0.3.0', 'module_version': '1.0.0',
                     'atcd_mat': {'fdr': {'hta': True}}, 'atcd_obs': {'fcs': 'autre', 'fcs_detail': 'Précision ancienne'}}
            ancien = {
                **commun, 'module': 'placenta_gemellaire', 'module_version': '1.0.0', 'schema_version': '0.1.0',
                'configuration': 'bcba_separes',
                'renseignements_cliniques': {'atcd_obs': {'fcs': '4', 'resume': 'Résumé ancien'},
                                             'atcd_mat': {'fdr': {'hta': False, 'autre': True}}},
                'configurations': {'bcba_separes': {
                    'placenta_1': {'terme_sa': '29', 'macroscopie': {
                        'releve_nidf': 'Oui', 'releve_nidf_pct': '12', 'releve_nidf_nombre': '5',
                        'releve_nidf_taille': '1.2', 'releve_commentaires_macro': 'Note macro ancienne',
                    }},
                    'placenta_2': {'terme_sa': '29', 'macroscopie': {'releve_nidf': 'Non'}},
                }},
            }
            for document in (admin, ancien):
                reponse = client.post('/api/saisie', json=document)
                self.assertEqual(reponse.status_code, 200, reponse.get_data(as_text=True))
            for gabarit in ('placenta_gemellaire', 'complet'):
                reponse = client.post(f'/api/dossiers/{numero}/cr', json={'gabarit': gabarit})
                self.assertEqual(reponse.status_code, 200)
                texte = reponse.json['texte']
                for mention in ('29 SA', 'Précision ancienne', 'Résumé ancien',
                                'Présence de NIDF évaluée à 12%', 'Absence de NIDF',
                                'Remarques macroscopiques : Note macro ancienne'):
                    self.assertIn(mention, texte)
                self.assertNotIn('HTA', texte)
                self.assertIn('ATCD FCS : 4', texte)
                self.assertNotIn('Étude immunohistochimique', texte)
                self.assertNotIn('nombre : 5', texte)
                self.assertNotIn('taille : 1,2 cm', texte)
            sauvegarde = client.get(f'/api/saisie/{numero}/placenta_gemellaire')
            self.assertEqual(sauvegarde.json['configurations'], ancien['configurations'])

    def test_compte_rendu_avec_immunohistochimie_seule(self):
        with TemporaryDirectory(prefix='placenta-immunohistochimie-') as temporaire:
            base = Path(temporaire)
            importer(base)
            client = creer_app(base, ROOT).test_client()
            numero = 'DEMO-IMMUNOHISTOCHIMIE-SEULE'
            doc = {
                'dossier': numero, 'operateur': 'TEST', 'module': 'placenta_gemellaire',
                'module_version': '1.0.0', 'schema_version': '0.1.0', 'configuration': 'bcba_separes',
                'configurations': {'bcba_separes': {'placenta_2': {
                    'microscopie': {'immunohistochimie': {'contextes': ['cordon']}},
                }}},
            }
            self.assertEqual(client.post('/api/saisie', json=doc).status_code, 200)
            for gabarit in ('placenta_gemellaire', 'complet'):
                reponse = client.post(f'/api/dossiers/{numero}/cr', json={'gabarit': gabarit})
                self.assertEqual(reponse.status_code, 200)
                texte = reponse.json['texte']
                self.assertEqual(texte.count('Étude immunohistochimique'), 1)
                self.assertNotIn('Jumeau 1', texte)
                self.assertIn('Contexte de l’étude — Cordon.', texte)
                positions = [texte.index(t) for t in ('Microscopie', 'Jumeau 2', 'Étude immunohistochimique')]
                self.assertEqual(positions, sorted(positions))

    def saisir_immunohistochimie(self, page):
        j1 = page.locator('#p1_immunohistochimie')
        j2 = page.locator('#p2_immunohistochimie')
        for widget in (j1, j2):
            self.assertTrue(widget.evaluate('(e) => e === e.parentElement.lastElementChild'))
            self.assertTrue(widget.locator('.ihc-resultats').is_hidden())
        self.assertEqual(j1.locator('fieldset .chip span').all_text_contents(), [
            'Villite', 'Intervillite', 'Cordon', 'Déciduite basale', 'Chorioangiome', 'Choriocarcinome', 'Autre',
        ])
        j1.get_by_label('Villite', exact=True).check()
        j1.get_by_label('Autre', exact=True).check()
        j1.get_by_label('Précision du contexte').fill('Contexte <fictif> jumeau 1')
        j2.get_by_label('Intervillite', exact=True).check()

        def ajouter(widget, recherche, nom):
            widget.get_by_text('Ajouter un anticorps', exact=True).click()
            widget.get_by_role('searchbox').fill(recherche)
            widget.get_by_role('button', name=nom, exact=True).click()

        ajouter(j1, 'cd3', 'CD3')
        j1.get_by_label('CD3 positif', exact=True).check()
        j1.get_by_label('CD3 négatif', exact=True).check()
        self.assertFalse(j1.get_by_label('CD3 positif', exact=True).is_checked())
        j1.get_by_label('CD3 négatif', exact=True).uncheck()
        self.assertFalse(j1.get_by_label('CD3 négatif', exact=True).is_checked())
        j1.get_by_label('CD3 positif', exact=True).check()
        j1.get_by_label('Précisions — CD3').fill('Marquage focal jumeau 1')
        ajouter(j1, '20', 'CD20')
        j1.get_by_label('Précisions — CD20').fill('Distribution focale sans qualification')
        ajouter(j1, '34', 'CD34')
        ajouter(j1, '68', 'CD68')
        j1.get_by_role('button', name='Retirer CD68').click()
        self.assertEqual(j1.get_by_role('button', name='Retirer CD68').count(), 0)
        ajouter(j2, 'cd68', 'CD68')
        j2.get_by_label('CD68 négatif', exact=True).check()
        self.assertEqual(j2.get_by_label('CD3 positif', exact=True).count(), 0)

        j1.get_by_text('Ajouter un anticorps', exact=True).click()
        j1.get_by_role('searchbox').fill('cd3')
        self.assertEqual(j1.get_by_role('button', name='CD3', exact=True).count(), 0)
        self.assertEqual(j1.get_by_role('button', name='CD34', exact=True).count(), 0)
        j1.get_by_role('searchbox').press('Escape')

        viewport = page.viewport_size
        try:
            for largeur in (1100, 390):
                page.set_viewport_size({'width': largeur, 'height': viewport['height']})
                for identifiant in ('#p1_immunohistochimie_anticorps_cd3', '#p2_immunohistochimie_anticorps_cd68'):
                    boites = page.locator(identifiant + ' > *').evaluate_all("""elements =>
                        elements.map(e => {
                            const {x, y, width, height} = e.getBoundingClientRect();
                            return {x, largeur: width, milieu: y + height / 2};
                        })""")
                    self.assertEqual(len(boites), 5)
                    self.assertEqual([b['x'] for b in boites], sorted(b['x'] for b in boites))
                    self.assertLess(max(b['milieu'] for b in boites) - min(b['milieu'] for b in boites), 2)
                    self.assertGreater(boites[3]['largeur'], max(b['largeur'] for b in boites[1:3]))
        finally:
            page.set_viewport_size(viewport)

    def verifier(self, url):
        with sync_playwright() as pw:
            executable = os.environ.get('MONOLITHE_CHROMIUM')
            options = {'executable_path': executable} if executable else {}
            browser = pw.chromium.launch(**options)
            page = browser.new_page()
            erreurs = []
            page.on('pageerror', lambda e: erreurs.append(str(e)))
            page.goto(url + '/?dossier=DEMO_SLO_001')
            onglet = page.locator('[data-o=m_placenta] + [data-o=m_placenta_gemellaire]')
            self.assertEqual(onglet.inner_text(), 'Placenta gémellaire')
            onglet.click()
            self.assertIn('/modules/placenta_gemellaire', page.get_by_role('link', name='Le saisir maintenant').get_attribute('href'))
            page.goto(f'{url}/modules/placenta_gemellaire?dossier=DEMO_SLO_001')
            page.locator('#clin_identite_nom_mere').wait_for()
            self.assertTrue(page.locator('#clin_identite_nom_mere').is_disabled())
            self.assertEqual(page.locator('#clin_issue_terme_sa').input_value(), '19')

            for configuration, suffixe in [('bcba_separes', 'SEPARES'), ('bcba_fusionnes', 'FUSIONNES')]:
                with self.subTest(configuration=configuration):
                    numero = f'DEMO-JUMEAUX-{suffixe}'
                    fusionnes = configuration == 'bcba_fusionnes'
                    page.goto(f'{url}/modules/placenta_gemellaire?dossier={numero}&operateur=TEST')
                    page.locator('#configuration:enabled').wait_for()
                    selecteur = page.locator('#configuration')
                    self.assertEqual(selecteur.locator('option[value]:not([value=""])').all_text_contents(),
                                     ['BCBA / PP séparés', 'BCBA / PP fusionnés', 'MCBA', 'MCMA'])
                    for future in ('mcba', 'mcma'):
                        selecteur.select_option(future)
                        self.assertEqual(page.locator('#sections section h2').all_text_contents(),
                                         ['Macroscopie', 'Microscopie', 'Conclusion'])
                        self.assertEqual(page.locator('#p1_macro_01').count(), 0)
                    selecteur.select_option(configuration)
                    separes = configuration == 'bcba_separes'
                    self.assertEqual(page.locator('nav[aria-label="Sections du placenta"] a').all_text_contents(),
                                     ['Renseignements cliniques', 'Macroscopie', 'Microscopie', 'Conclusion'])
                    self.assertEqual(page.locator('.ihc-placenta').count(), 2 if separes else 0)
                    self.assertTrue(page.locator('#clin_identite_nom_mere').is_enabled())
                    self.assertEqual(page.locator('#clin_grossesse_facteurs input:checked').count(), 0)
                    self.assertEqual(page.locator('.effacer').count(), 0)
                    self.assertEqual(page.locator('button[aria-label^="Effacer"]').count(), 0)
                    if separes:
                        singleton = browser.new_page()
                        try:
                            singleton.goto(f'{url}/modules/placenta?dossier=DEMO-SINGLETON-COMPARAISON&operateur=TEST')
                            singleton.wait_for_function('numeroCharge === "DEMO-SINGLETON-COMPARAISON" && !charge')
                            page.wait_for_function('document.querySelector("#styles-legacy").disabled')
                            styles = """e => {
                                const s = getComputedStyle(e);
                                return [s.fontFamily, s.fontSize, s.color, s.backgroundColor, s.borderRadius];
                            }"""
                            for simple, jumeau in (
                                ('#macro_01', '#p1_macro_01'), ('#macro_02', '#p1_macro_02'),
                                ('#clin_identite_nom_mere', '#clin_identite_nom_mere'),
                                ('#g_micro_01 label.chip', '#g_p1_micro_01 label.chip'),
                            ):
                                self.assertEqual(singleton.locator(simple).first.evaluate(styles),
                                                 page.locator(jumeau).first.evaluate(styles))
                        finally:
                            singleton.close()
                        interaction = page.evaluate("""() => {
                            const radioLabel = document.querySelector('#p1_reperage_cordon_0').closest('label');
                            const radio = radioLabel.querySelector('input');
                            radio.checked = false;
                            radioLabel.dataset.radioChecked = 'false';
                            radioLabel.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true}));
                            radioLabel.click();
                            const premier = radio.checked;
                            radioLabel.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true}));
                            radioLabel.click();
                            const second = radio.checked;
                            const multiple = document.querySelector('#p1_micro_08_0');
                            const multipleLabel = multiple.closest('label');
                            multiple.checked = false;
                            multipleLabel.click();
                            const multiplePremier = multiple.checked;
                            multipleLabel.click();
                            return {premier, second, multiplePremier, multipleSecond:multiple.checked,
                                    valeurRadio:configurations.bcba_separes.placenta_1.macroscopie.reperage_cordon};
                        }""")
                        self.assertEqual(interaction, {'premier': True, 'second': False,
                                                       'multiplePremier': True, 'multipleSecond': False,
                                                       'valeurRadio': ''})
                    page.locator('#clin_jumeau_1_poids_naissance').fill('320')
                    page.locator('#clin_jumeau_2_poids_naissance').fill('280')
                    page.locator('#clin_jumeau_1_sexe').select_option('M')
                    page.locator('#clin_jumeau_2_sexe').select_option('F')
                    page.locator('#clin_grossesse_facteurs_diabete_gestationnel').check()
                    for i in (1, 2):
                        page.locator(f'#p{i}_macro_01').fill(str(i * 100))
                    page.locator('#clin_issue_terme_sa').fill('27')
                    if separes:
                        self.assertEqual(page.locator('#p1_terme_sa').inner_text(), '27 SA')
                        self.assertEqual(page.locator('input.terme-placenta').count(), 0)
                        page.locator('#clin_issue_terme_sa').fill('28')
                    else:
                        self.assertEqual(page.locator('#p1_terme_sa').input_value(), '27')
                        page.locator('#p2_terme_sa').fill('28')
                        self.assertEqual(page.locator('#p1_terme_sa').input_value(), '28')
                    self.assertEqual(page.locator('#clin_issue_terme_sa').input_value(), '28')
                    page.locator('#clin_issue_terme_j').fill('3')
                    if separes:
                        self.assertEqual(page.locator('output.terme-placenta').all_text_contents(),
                                         ['28 SA + 3 j', '28 SA + 3 j'])
                        self.assertEqual(page.locator('main h2 .n').all_text_contents(),
                                         [f'{n:02d}' for n in range(1, 10)])
                        self.assertEqual(page.locator('.jumeau-clinique legend').all_text_contents(),
                                         ['Jumeau 1', 'Jumeau 2'])
                        self.assertEqual(page.get_by_role('heading', name='Grossesses précédentes').count(), 0)
                        for identifiant, valeur in {'gestite': '5', 'parite': '2', 'fcs': '3',
                                                     'ivg': '0', 'autre': 'Antécédent fictif'}.items():
                            page.locator('#clin_atcd_obs_' + identifiant).fill(valeur)
                        for facteur in ('hta', 'diabete', 'tabac', 'alcool', 'autre'):
                            case = page.locator('#clin_atcd_mat_fdr_' + facteur)
                            case.locator('..').click()
                            self.assertTrue(case.is_checked())
                            case.locator('..').click()
                            self.assertFalse(case.is_checked())
                        page.locator('#clin_atcd_mat_fdr_autre').check()
                        page.locator('#clin_circuit_date_naissance').fill('12/2025')
                        self.assertTrue(page.get_by_label('ATCD FCS', exact=True).is_visible())
                        self.assertTrue(page.get_by_label('ATCD IVG', exact=True).is_visible())
                        for champ in ('issue_multiple', 'issue_indication', 'grossesse_risque_t21', 'grossesse_bhcg',
                                      'grossesse_pappa', 'grossesse_lcc', 'grossesse_cn', 'grossesse_histoire_clinique'):
                            self.assertEqual(page.locator('#clin_' + champ).count(), 0)
                        detail_risque = page.locator('#clin_atcd_mat_fdr_autre_detail')
                        detail_risque.fill('Facteur fictif documenté')
                        page.locator('#clin_atcd_mat_fdr_autre').uncheck()
                        self.assertTrue(detail_risque.is_hidden())
                        page.locator('#clin_atcd_mat_fdr_autre').check()
                        self.assertEqual(detail_risque.input_value(), 'Facteur fictif documenté')
                        examen = page.locator('#clin_circuit_date_examen')
                        examen.fill('03/2026')
                        examen.click()
                        calendrier = page.locator('#clin_circuit_date_examen_calendrier')
                        self.assertTrue(calendrier.is_visible())
                        self.assertLessEqual(calendrier.bounding_box()['y'] - examen.bounding_box()['y'], 48)
                        calendrier.get_by_role('button', name='03/03/2026', exact=True).click()
                        self.assertTrue(calendrier.is_hidden())
                        self.assertEqual(examen.input_value(), '03/03/2026')
                        naissance = page.locator('#clin_circuit_date_naissance')
                        naissance.click()
                        self.assertTrue(page.locator('#clin_circuit_date_naissance_calendrier').is_visible())
                        naissance.press('Escape')
                        self.assertEqual(naissance.input_value(), '12/2025')
                    else:
                        for champ in ('issue_multiple', 'issue_indication', 'grossesse_risque_t21', 'grossesse_bhcg',
                                      'grossesse_pappa', 'grossesse_lcc', 'grossesse_cn', 'grossesse_histoire_clinique'):
                            self.assertTrue(page.locator('#clin_' + champ).is_visible())
                    for i in (1, 2):
                        page.locator(f'#p{i}_conditions_masse').select_option('fraiche_paree')
                    self.assertEqual(page.locator('.reference-placenta').count(), 2)
                    self.assertTrue(all('10.1017/9781316848616.041' in texte
                                        for texte in page.locator('.reference-placenta').all_text_contents()))
                    for i in (1, 2):
                        tableau = page.locator(f'#p{i}_resultatsPercentilesPlacenta')
                        self.assertEqual(tableau.locator('th').all_text_contents(),
                                         ['Valeur', 'Référence', 'Z-score', 'Percentile'])
                        self.assertEqual(tableau.locator('td').all_text_contents(),
                                         [f'{i * 100} g', '—', '—', '—'])
                    page.locator('#p2_macro_02').fill('P40')
                    self.assertEqual(page.locator('#p2_resultatsPercentilesPlacenta td').last.inner_text(), 'P40')
                    page.locator('#p1_micro_01_2').check()
                    page.locator('#p2_micro_01_5').check()
                    if fusionnes:
                        self.assertEqual(page.locator('#macroscopie .bloc > h3').all_text_contents(),
                                         ['Ensemble placentaire', 'Placenta 1', 'Placenta 2'])
                        for identifiant, v in {'ensemble_poids': '355', 'ensemble_longueur': '26',
                                              'ensemble_largeur': '19', 'ensemble_epaisseur': '2.6',
                                              'ensemble_distance': '8.5', 'p1_pourcentage': '40',
                                              'p2_pourcentage': '60'}.items():
                            page.locator('#' + identifiant).fill(v)
                        for i in (1, 2):
                            self.assertFalse(page.locator(f'#p{i}_micro_02_bichoriale').is_checked())
                        page.locator('#p1_micro_02_bichoriale').check()
                    else:
                        self.assertEqual(page.locator('#ensemble_poids').count(), 0)
                        self.assertEqual(page.locator('.bichoriale').count(), 0)
                        self.assertEqual(page.locator('#p1_releve_cordon_longueur').count(), 1)
                        self.assertEqual(page.locator('#p2_releve_commentaire_villosites').count(), 1)
                        self.assertEqual(page.locator('#p1_reperage_cordon_0').get_attribute('type'), 'radio')
                        self.assertFalse(page.locator('#p1_reperage_cordon_0').is_checked())
                        self.assertEqual(page.locator('#blocs_apres_fixation').count(), 1)
                        self.assertEqual(page.locator('#p1_releve_inclusion_blocs').count(), 0)
                        page.evaluate("""() => {
                            configurations.bcba_separes.placenta_1.macroscopie.releve_inclusion_blocs = "2";
                            configurations.bcba_separes.placenta_2.macroscopie.releve_inclusion_blocs = "3";
                            afficher();
                        }""")
                        self.assertEqual(page.locator('#blocs_apres_fixation').input_value(), '5')
                        reperage = page.locator('#p1_reperage_cordon_0')
                        reperage.focus()
                        page.keyboard.press('Space')
                        self.assertTrue(reperage.is_checked())
                        page.keyboard.press('Space')
                        self.assertFalse(reperage.is_checked())
                        page.locator('#p1_reperage_cordon_0').locator('..').click()
                        page.locator('#p2_reperage_cordon_2').locator('..').click()
                        for i, index in ((1, 1), (2, 2)):
                            pct = page.locator(f'#p{i}_releve_membranes_marginee_pct')
                            self.assertTrue(pct.is_hidden())
                            groupe = page.locator(f'#g_p{i}_releve_membranes_insertion')
                            self.assertEqual(groupe.locator('.chip span').all_text_contents(),
                                             ['Normal', 'Marginal', 'Circumvallé'])
                            page.locator(f'#p{i}_releve_membranes_insertion_{index}').check()
                            self.assertTrue(pct.is_visible())
                            self.assertLess(pct.bounding_box()['width'], 100)
                            pct.fill(str(20 * i))
                            page.locator(f'#p{i}_releve_membranes_insertion_0').check()
                            self.assertTrue(pct.is_hidden())
                            page.locator(f'#p{i}_releve_membranes_insertion_{index}').check()
                            self.assertEqual(pct.input_value(), str(20 * i))
                            for cle, libelle in (
                                ('releve_membranes_aspect_autre', 'Aspect fictif'),
                                ('reperage_cordon_autre', 'Repérage fictif'),
                                ('macro_08_autre', 'Vaisseaux fictifs'),
                                ('releve_cordon_particularites_autre', 'Particularité fictive'),
                                ('releve_remarques_choriale', 'Remarque choriale fictive'),
                                ('releve_remarques_basale', 'Remarque basale fictive'),
                            ):
                                page.locator(f'#p{i}_{cle}').fill(f'{libelle} {i}')
                            for identifiant, precedent in (
                                ('releve_membranes_marginee_pct', 'releve_membranes_insertion_2'),
                                ('releve_membranes_aspect_autre', 'releve_membranes_aspect_2'),
                                ('reperage_cordon_autre', 'reperage_cordon_2'),
                            ):
                                saisie = page.locator(f'#p{i}_{identifiant}').bounding_box()
                                choix = page.locator(f'#p{i}_{precedent}').locator('..').bounding_box()
                                self.assertGreaterEqual(saisie['x'], choix['x'] + choix['width'])
                                self.assertLess(saisie['y'], choix['y'] + choix['height'])
                                self.assertGreater(saisie['y'] + saisie['height'], choix['y'])
                            zone_vaisseaux = page.locator(f'#p{i}_macro_08_autre')
                            choix_vaisseaux = page.locator(f'#g_p{i}_macro_08 .chips')
                            self.assertGreater(zone_vaisseaux.bounding_box()['y'],
                                               choix_vaisseaux.bounding_box()['y'] + choix_vaisseaux.bounding_box()['height'])
                        page.locator('#p1_releve_cordon_longueur').fill('12')
                        page.locator('#p2_releve_cordon_longueur').fill('23')
                        page.locator('#p1_releve_commentaire_villosites').fill('Observation jumeau 1')
                        page.locator('#p2_releve_commentaire_villosites').fill('Observation jumeau 2')
                        for i in (1, 2):
                            plaque = page.locator(f'#p{i}_micro_plaque_choriale')
                            self.assertEqual(plaque.locator('legend').all_text_contents(),
                                             ['Vaisseaux', 'Amnios', 'Inflammation'])
                            self.assertEqual(plaque.locator('xpath=preceding-sibling::*[1]//legend').text_content(),
                                             'Cordon')
                            rangs = [
                                ('macro_19', 'macro_20'),
                                ('releve_thrombose_intervilleuse_nombre', 'releve_thrombose_intervilleuse_taille'),
                            ]
                            colonnes = []
                            for compte, dimension in rangs:
                                self.assertEqual(page.locator(f'#l_p{i}_{dimension}').text_content(), 'Taille max. (cm)')
                                nombre, taille = [page.locator(f'#p{i}_{champ}').bounding_box()
                                                  for champ in (compte, dimension)]
                                self.assertEqual(nombre['y'], taille['y'])
                                colonnes.append((nombre['x'], taille['x'], nombre['width'], taille['width']))
                                page.locator(f'#p{i}_{compte}').fill(str(i + 1))
                                page.locator(f'#p{i}_{dimension}').fill(f'{i}.5')
                            self.assertEqual(colonnes, [colonnes[0]] * len(rangs))

                            for ancien in ('releve_nidf_nombre', 'releve_nidf_taille', 'releve_nidf',
                                           'releve_nidf_pct', 'releve_commentaires_macro'):
                                self.assertEqual(page.locator(f'#p{i}_{ancien}').count(), 0)
                            volume = page.locator(f'#p{i}_releve_nidf_volume_pct')
                            self.assertEqual(volume.get_attribute('type'), 'number')
                            self.assertEqual(volume.locator('..').locator('span').all_text_contents(),
                                             ['Pourcentage du volume', '%'])
                            volume.fill('100.1')
                            self.assertFalse(volume.evaluate('(e) => e.checkValidity()'))
                            volume.fill('12.5' if i == 1 else '0')

                            remarque = page.locator(f'#p{i}_releve_remarques_tranches')
                            remarque.fill(f'Remarque fictive {i}')
                            titre = page.locator(f'#p{i}_titre_remarque_tranches')
                            self.assertEqual(titre.text_content(), 'Remarque sur les tranches')
                            style = '(e) => ["fontFamily", "fontSize", "fontWeight"].map(k => getComputedStyle(e)[k])'
                            lesion = titre.locator('..').get_by_role('heading', name='NIDF')
                            self.assertEqual(titre.evaluate(style), lesion.evaluate(style))
                            longueur = page.locator(f'#p{i}_releve_cordon_longueur')
                            g_longueur = longueur.locator('..')
                            self.assertEqual(g_longueur.locator('span').all_text_contents(), ['Longueur', 'cm'])
                            self.assertLess(longueur.bounding_box()['width'], 100)
                            self.assertGreater(longueur.bounding_box()['x'],
                                               g_longueur.locator('span').first.bounding_box()['x'])
                        page.locator('#p1_micro_05_1').check()
                        page.locator('#p2_micro_05_3').check()
                        self.saisir_immunohistochimie(page)
                        nombre_blocs = page.locator('#blocs_apres_fixation')
                        nombre_blocs.fill('2.5')
                        self.assertFalse(nombre_blocs.evaluate('(e) => e.checkValidity()'))
                        nombre_blocs.fill('7')

                    conclusion = page.locator('#conclusion')
                    conclusion.get_by_label('hypotrophique', exact=True).check()
                    conclusion.get_by_label('eutrophique', exact=True).check()
                    conclusion.get_by_label('hypotrophique', exact=True).uncheck()
                    conclusion.get_by_label('des lésions de malperfusion vasculaire maternelle', exact=True).check()
                    conclusion.get_by_label('légères', exact=True).check()
                    conclusion.get_by_label('des lésions de villite chronique', exact=True).check()
                    conclusion.get_by_label('de bas grade multifocale', exact=True).check()
                    with page.expect_response(lambda r: r.url.endswith('/api/saisie') and r.request.method == 'POST') as response:
                        page.locator('#hubSave').click()
                    self.assertEqual(response.value.status, 200, response.value.text())
                    page.reload()
                    page.locator('#configuration:enabled').wait_for()
                    self.assertEqual(selecteur.input_value(), configuration)
                    self.assertEqual(page.locator('#p1_macro_01').input_value(), '100')
                    self.assertEqual(page.locator('#p2_macro_01').input_value(), '200')
                    self.assertTrue(page.locator('#p1_micro_01_2').is_checked())
                    self.assertTrue(page.locator('#p2_micro_01_5').is_checked())
                    self.assertFalse(page.locator('#p2_micro_01_2').is_checked())
                    for v in ('eutrophique', 'légères', 'de bas grade multifocale'):
                        self.assertTrue(conclusion.get_by_label(v, exact=True).is_checked())
                    self.assertFalse(conclusion.get_by_label('hypotrophique', exact=True).is_checked())
                    if fusionnes:
                        self.assertTrue(page.locator('#p1_micro_02_bichoriale').is_checked())
                        self.assertFalse(page.locator('#p2_micro_02_bichoriale').is_checked())
                        self.assertEqual(page.locator('#ensemble_distance').input_value(), '8.5')
                        self.assertEqual(page.locator('#p1_pourcentage').input_value(), '40')
                        self.assertEqual(page.locator('#p2_pourcentage').input_value(), '60')
                    else:
                        self.assertTrue(page.locator('#p1_reperage_cordon_0').is_checked())
                        self.assertFalse(page.locator('#p1_reperage_cordon_2').is_checked())
                        self.assertTrue(page.locator('#p2_reperage_cordon_2').is_checked())
                        self.assertEqual(page.locator('#p1_releve_cordon_longueur').input_value(), '12')
                        self.assertEqual(page.locator('#p2_releve_cordon_longueur').input_value(), '23')
                        self.assertEqual(page.locator('#p1_releve_commentaire_villosites').input_value(), 'Observation jumeau 1')
                        self.assertEqual(page.locator('#p2_releve_commentaire_villosites').input_value(), 'Observation jumeau 2')
                        self.assertEqual(page.locator('#blocs_apres_fixation').input_value(), '7')
                        self.assertEqual(page.locator('#p1_releve_nidf_volume_pct').input_value(), '12.5')
                        self.assertEqual(page.locator('#p2_releve_nidf_volume_pct').input_value(), '0')
                        self.assertEqual(page.locator('#p2_releve_remarques_tranches').input_value(), 'Remarque fictive 2')
                        self.assertTrue(page.locator('#p1_micro_05_1').is_checked())
                        self.assertFalse(page.locator('#p2_micro_05_1').is_checked())
                        self.assertTrue(page.locator('#p2_micro_05_3').is_checked())
                        j1 = page.locator('#p1_immunohistochimie')
                        j2 = page.locator('#p2_immunohistochimie')
                        self.assertTrue(j1.get_by_label('Villite', exact=True).is_checked())
                        self.assertEqual(j1.get_by_label('Précision du contexte').input_value(), 'Contexte <fictif> jumeau 1')
                        self.assertTrue(j1.get_by_label('CD3 positif', exact=True).is_checked())
                        self.assertFalse(j1.get_by_label('CD20 positif', exact=True).is_checked())
                        self.assertFalse(j1.get_by_label('CD20 négatif', exact=True).is_checked())
                        self.assertEqual(j1.get_by_label('Précisions — CD20').input_value(),
                                         'Distribution focale sans qualification')
                        self.assertTrue(j2.get_by_label('Intervillite', exact=True).is_checked())
                        self.assertTrue(j2.get_by_label('CD68 négatif', exact=True).is_checked())
                        self.assertEqual(j1.get_by_label('CD68 négatif', exact=True).count(), 0)
                        self.assertEqual(page.locator('#clin_circuit_date_examen').input_value(), '03/03/2026')
                        self.assertEqual(page.locator('#clin_circuit_date_naissance').input_value(), '12/2025')
                        self.assertEqual(page.locator('#clin_atcd_obs_autre').input_value(), 'Antécédent fictif')
                        self.assertTrue(page.locator('#clin_atcd_mat_fdr_autre').is_checked())
                        self.assertEqual(page.locator('#clin_atcd_mat_fdr_autre_detail').input_value(),
                                         'Facteur fictif documenté')
                        self.assertEqual(page.locator('#p1_macro_08_autre').input_value(), 'Vaisseaux fictifs 1')
                        self.assertEqual(page.locator('#p2_macro_08_autre').input_value(), 'Vaisseaux fictifs 2')
                        self.assertEqual(page.locator('#p1_releve_membranes_marginee_pct').input_value(), '20')
                        self.assertEqual(page.locator('#p2_releve_membranes_marginee_pct').input_value(), '40')
                        self.assertFalse(page.locator('#clin_atcd_mat_fdr_hta').is_checked())
                    self.assertEqual(page.locator('#clin_jumeau_1_poids_naissance').input_value(), '320')
                    self.assertEqual(page.locator('#clin_jumeau_2_poids_naissance').input_value(), '280')
                    self.assertEqual(page.locator('#clin_jumeau_1_sexe').input_value(), 'M')
                    self.assertEqual(page.locator('#clin_jumeau_2_sexe').input_value(), 'F')
                    self.assertTrue(page.locator('#clin_grossesse_facteurs_diabete_gestationnel').is_checked())

                    page.goto(f'{url}/?dossier={numero}')
                    page.locator('[data-o=m_placenta_gemellaire]').click()
                    self.assertIn('Rouvrir ce module', page.locator('#panneau > :first-child').inner_text())
                    page.locator('[data-o=cr]').click()
                    page.locator('#crGabarit option[value=placenta_gemellaire]').wait_for(state='attached')
                    page.locator('#crGabarit').select_option('placenta_gemellaire')
                    page.get_by_role('button', name='Produire un brouillon').click()
                    page.locator('#crPre').wait_for()
                    texte = '\n'.join(ligne for ligne in page.locator('#crPre').inner_text().splitlines() if ligne.strip())
                    prefixe = 'fusionnés' if fusionnes else 'séparés'
                    diagnostic = (f'Grossesse gémellaire bichoriale biamniotique à placentas {prefixe}.'
                                  if separes else
                                  f'Placenta gémellaire bichorial biamniotique à placentas {prefixe}.')
                    self.assertIn('Conclusion\n' + diagnostic, texte)
                    self.assertLess(texte.index('Renseignements cliniques'), texte.index('Macroscopie'))
                    titre_macro = 'Placenta jumeau' if separes else 'Placenta'
                    titre_micro = 'Jumeau' if separes else 'Placenta'
                    for ligne in (f'{titre_macro} 1\nLe placenta pèse 100 g.',
                                  f'{titre_macro} 2\nLe placenta pèse 200 g.',
                                  f'{titre_micro} 1\nL’amnios est cubique.',
                                  f'{titre_micro} 2\nL’amnios est exfolié.',
                                  'Le placenta est eutrophique.', 'malperfusion vasculaire maternelle (légères).',
                                  'villite chronique (de bas grade multifocale).'):
                        if fusionnes and ligne.startswith('Placenta 1\nL’amnios'):
                            self.assertIn('Placenta 1\nLa membrane est de type bichorial.\nL’amnios est cubique.', texte)
                        else:
                            self.assertIn(ligne, texte)
                    self.assertNotIn('hypotrophique', texte)
                    self.assertNotIn('technique HES', texte)
                    self.assertIn('28 SA + 3 j', texte)
                    self.assertIn('P40', texte)
                    if fusionnes:
                        for mention in ('355 g', '26 cm', '19 cm', '2,6 cm', '40 %', '60 %', '8,5 cm'):
                            self.assertIn(mention, texte)
                        self.assertEqual(texte.count('La membrane est de type bichorial.'), 1)
                        self.assertNotIn('Étude immunohistochimique', texte)
                    else:
                        self.assertNotIn('de type bichorial', texte)
                        for mention in (
                            'Placenta jumeau 1', 'Placenta jumeau 2', 'Jumeau 1', 'Jumeau 2',
                            'Nombre total de blocs : 7 blocs.',
                            'Jumeau 1 — poids de naissance : 320 g ; sexe : masculin.',
                            'Jumeau 2 — poids de naissance : 280 g ; sexe : féminin.',
                            'Cordon ombilical — repéré par un clamp.',
                            'Cordon ombilical — non repéré.',
                            'Observation jumeau 1.', 'Observation jumeau 2.',
                            'Gestité : 5', 'Parité : 2', 'ATCD FCS : 3',
                            'ATCD IVG : 0', 'Autre : Antécédent fictif', 'Facteurs de risque : autre (Facteur fictif documenté)',
                            'Présence de NIDF sur 12,5 % du volume.', 'Absence de NIDF.',
                            'Remarque sur les tranches : Remarque fictive 1.',
                            'Remarque sur les tranches : Remarque fictive 2.',
                            '2 kystes trophoblastiques de 1,5 cm de grand axe maximal',
                            '3 thromboses intervilleuses de 2,5 cm de grand axe maximal',
                            'marginée sur 20 % de la circonférence', 'circumvallée sur 40 % de la circonférence',
                            'Aspect fictif 1', 'Repérage fictif 2', 'Vaisseaux fictifs 1',
                            'Particularité fictive 2', 'Remarque choriale fictive 1', 'Remarque basale fictive 2',
                            'thrombose des vaisseaux chorioallantoïdiens', 'pseudokystes cytotrophoblastiques',
                        ):
                            self.assertIn(mention, texte)
                        self.assertLess(texte.index('Macroscopie'), texte.index('Microscopie'))
                        self.assertLess(texte.index('Microscopie'), texte.index('Conclusion'))
                    placenta_simple = page.request.post(f'{url}/api/saisie', data={
                        'module': 'placenta', 'module_version': '1.1.0', 'schema_version': '0.1.0',
                        'dossier': numero, 'operateur': 'TEST',
                        'sections': [{'id': 'macroscopie', 'champs': {'macro_01': 999}}],
                    })
                    self.assertTrue(placenta_simple.ok, placenta_simple.text())
                    complet = page.request.post(f'{url}/api/dossiers/{numero}/cr', data={'gabarit': 'complet'})
                    self.assertTrue(complet.ok)
                    texte_complet = complet.json()['texte']
                    self.assertIn('>Placenta</h2>', texte_complet)
                    self.assertNotIn('999 g', texte_complet)
                    self.assertNotIn('technique HES', texte_complet)
                    self.assertIn('28 SA', texte_complet)
                    self.assertIn('P40', texte_complet)
                    if separes:
                        for compte_rendu in (texte, texte_complet):
                            self.assertEqual(compte_rendu.count('Étude immunohistochimique'), 2)
                            marques = ('L’amnios est cubique.', 'CD3 — positif (+) — Marquage focal jumeau 1.',
                                       'CD20 — Distribution focale sans qualification.', 'CD34.',
                                       'L’amnios est exfolié.', 'Contexte de l’étude — Intervillite.',
                                       'CD68 — négatif (−).')
                            positions = [compte_rendu.index(marque) for marque in marques]
                            self.assertEqual(positions, sorted(positions))
                        self.assertIn('Contexte de l’étude — Villite et Autre (Contexte <fictif> jumeau 1).', texte)
                        self.assertIn('Contexte &lt;fictif&gt; jumeau 1', texte_complet)
                    export = page.request.get(f'{url}/api/dossiers/{numero}/export.json')
                    self.assertTrue(export.ok)
                    archives = export.json()
                    gemellaire = next(doc for doc in archives['saisies'] if doc['module'] == 'placenta_gemellaire')
                    self.assertEqual(gemellaire['renseignements_cliniques']['issue']['terme_sa'], '28')
                    self.assertEqual(gemellaire['renseignements_cliniques']['jumeaux'][1]['poids_naissance'], '280')
                    self.assertTrue(archives['comptes_rendus'])
                    for attendu in (diagnostic,
                                    'Le placenta pèse 100 g.', 'Le placenta pèse 200 g.', 'Le placenta est eutrophique.'):
                        self.assertIn(escape(attendu), texte_complet)
                    if separes:
                        for attendu in (
                            'Nombre total de blocs : 7 blocs.', 'ATCD IVG : 0',
                            'Autre : Antécédent fictif', 'Facteurs de risque : Autre (Facteur fictif documenté)',
                            'Présence de NIDF sur 12,5 % du volume.', 'Absence de NIDF.',
                            'Remarque sur les tranches : Remarque fictive 1.',
                            'Remarque sur les tranches : Remarque fictive 2.',
                            '2 kystes trophoblastiques de 1,5 cm de grand axe maximal',
                            '3 thromboses intervilleuses de 2,5 cm de grand axe maximal',
                            'marginée sur 20 % de la circonférence', 'circumvallée sur 40 % de la circonférence',
                            'Aspect fictif 1', 'Repérage fictif 2', 'Vaisseaux fictifs 1',
                            'Particularité fictive 2', 'Remarque choriale fictive 1', 'Remarque basale fictive 2',
                            'thrombose des vaisseaux chorioallantoïdiens', 'pseudokystes cytotrophoblastiques',
                        ):
                            self.assertIn(escape(attendu), texte_complet)
                        self.assertEqual(gemellaire['renseignements_cliniques']['atcd_obs']['ivg'], '0')
                        self.assertEqual(gemellaire['renseignements_cliniques']['atcd_mat']['fdr_autre_detail'],
                                         'Facteur fictif documenté')
                        placentas = gemellaire['configurations'][configuration]
                        ihc1 = placentas['placenta_1']['microscopie']['immunohistochimie']
                        ihc2 = placentas['placenta_2']['microscopie']['immunohistochimie']
                        self.assertEqual(ihc1['contextes'], ['villite', 'autre'])
                        self.assertEqual(ihc1['anticorps'], [
                            {'id': 'cd3', 'nom': 'CD3', 'resultat': 'positif', 'precisions': 'Marquage focal jumeau 1'},
                            {'id': 'cd20', 'nom': 'CD20', 'precisions': 'Distribution focale sans qualification'},
                            {'id': 'cd34', 'nom': 'CD34'},
                        ])
                        self.assertEqual(ihc2, {'contextes': ['intervillite'],
                                                'anticorps': [{'id': 'cd68', 'nom': 'CD68', 'resultat': 'negatif'}]})
                        for i in (1, 2):
                            macro = gemellaire['configurations'][configuration][f'placenta_{i}']['macroscopie']
                            self.assertEqual(macro['releve_membranes_marginee_pct'], str(20 * i))
                            self.assertEqual(macro['macro_08']['texte'], f'Vaisseaux fictifs {i}')
                            self.assertEqual(macro['reperage_cordon_autre'], f'Repérage fictif {i}')
                            self.assertEqual(macro['releve_nidf_volume_pct'], '12.5' if i == 1 else '0')
                            self.assertEqual(macro['releve_remarques_tranches'], f'Remarque fictive {i}')
                            self.assertEqual(macro['macro_20'], f'{i}.5')
                            self.assertEqual(macro['releve_thrombose_intervilleuse_taille'], f'{i}.5')
            self.assertEqual(erreurs, [])
            page.route('**/placenta-immunohistochimie/saisie.js', lambda route: route.fulfill(status=404, body=''))
            page.goto(f'{url}/modules/placenta_gemellaire?dossier=DEMO-IHC-404&operateur=TEST')
            page.locator('#configuration:enabled').select_option('bcba_separes')
            for i in (1, 2):
                self.assertTrue(page.locator(f'#p{i}_macro_01').is_visible())
                self.assertTrue(page.locator(f'#g_p{i}_micro_01').is_visible())
                widget = page.locator(f'#p{i}_immunohistochimie')
                self.assertIn('Rubrique indisponible', widget.get_by_role('status').inner_text())
            page.locator('#p2_macro_01').fill('240')
            page.locator('#p2_micro_01_5').check()
            conclusion = page.locator('#conclusion')
            conclusion.get_by_label('eutrophique', exact=True).check()
            self.assertTrue(conclusion.get_by_label('eutrophique', exact=True).is_checked())
            self.assertEqual(erreurs, [])
            browser.close()
