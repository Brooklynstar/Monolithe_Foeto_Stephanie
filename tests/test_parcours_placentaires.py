# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Recette des deux parcours dans le hub et du dossier JSON portable."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'hub/app'), str(ROOT / 'hub/outils')]
from importer_placenta_demo import importer
from serveur import creer_app
import dossiers_portables
import ingest


class ParcoursPlacentaires(unittest.TestCase):
    def test_json_portable_et_dossiers_anciens(self):
        with TemporaryDirectory() as temporaire, TemporaryDirectory() as copie:
            base = Path(temporaire)
            importer(base)
            client = creer_app(base, ROOT).test_client()
            self.assertEqual(client.get('/api/dossiers/DEMO_SLO_001').json['type_examen'], 'foetopathologique')
            numero = 'DEMO-PARC-ISOLE'
            infos = {'numero': numero, 'type_examen': 'placenta_isole'}
            self.assertEqual(client.post('/api/dossiers', json=infos).status_code, 201)
            self.assertEqual(client.post('/api/dossiers', json=infos).status_code, 409)
            export = client.get(f'/api/dossiers/{numero}/export.json')
            self.assertEqual(export.json['type_examen'], 'placenta_isole')
            self.assertEqual(export.json['saisies'], [])
            self.assertEqual(client.post(f'/api/dossiers/{numero}/cr', json={}).status_code, 400)
            document = {'dossier': numero, 'module': 'placenta_gemellaire', 'module_version': '1.0.0',
                        'schema_version': '0.1.0', 'configuration': 'bcba_separes', 'operateur': 'TEST'}
            incompatible = {**document, 'type_examen': 'foetopathologique'}
            self.assertEqual(client.post('/api/saisie', json=incompatible).status_code, 422)
            self.assertEqual(client.post('/api/saisie', json=document).status_code, 200)
            self.assertEqual(client.get(f'/api/dossiers/{numero}').json['statut'], 'complet')
            self.assertFalse(any(d['dossier'] == numero for d in client.get('/api/qualite').json['modules_manquants']))
            export_avec_saisie = client.get(f'/api/dossiers/{numero}/export.json')
            self.assertEqual(export_avec_saisie.json['saisies'][0]['type_examen'], 'placenta_isole')
            self.assertEqual(export_avec_saisie.json['placenta_actif'], 'placenta_gemellaire')
            cx, _ = ingest.ouvrir(Path(copie) / 'hub.sqlite')
            try:
                ingest.migrer(cx, ROOT / 'hub/app/migrations', bavard=False)
                for paquet, identifiant in ((export.json, 'DEMO-BROUILLON'), (export_avec_saisie.json, numero)):
                    paquet['dossier'] = identifiant
                    relu = dossiers_portables.importer(cx, Path(copie), json.dumps(paquet).encode(), 'test.json')
                    self.assertEqual(relu[0], 'info')
                    d = cx.execute('SELECT type_examen, placenta_actif FROM vue_dossiers WHERE numero=?',
                                   (identifiant,)).fetchone()
                    self.assertEqual(d['type_examen'], 'placenta_isole')
                    self.assertEqual(d['placenta_actif'], paquet['placenta_actif'])
            finally:
                cx.close()

    def test_dix_configurations_dans_le_hub(self):
        with TemporaryDirectory(prefix='parcours-placenta-') as temporaire:
            base = Path(temporaire)
            importer(base)
            serveur = make_server('127.0.0.1', 0, creer_app(base, ROOT))
            thread = Thread(target=serveur.serve_forever, daemon=True)
            thread.start()
            try:
                self.verifier_parcours(f'http://127.0.0.1:{serveur.server_port}')
            finally:
                serveur.shutdown()
                thread.join()
                serveur.server_close()

    def verifier_parcours(self, url):
        configurations = [
            ('singleton', 'Grossesse singleton'),
            ('bcba_separes', 'BCBA à placentas séparés'), ('bcba_fusionnes', 'BCBA à placentas fusionnés'),
            ('mcba', 'MCBA'), ('mcma', 'MCMA'),
        ]
        types = [('foetopathologique', 'Examen fœtopathologique complet'),
                 ('placenta_isole', 'Examen placentaire seul')]
        with sync_playwright() as pw:
            executable = os.environ.get('MONOLITHE_CHROMIUM')
            navigateur = pw.chromium.launch(**({'executable_path': executable} if executable else {}))
            page = navigateur.new_page()
            page.set_default_timeout(7000)
            erreurs = []
            page.on('pageerror', lambda e: erreurs.append(str(e)))
            page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {value: {
              write: async ([item]) => {window.copieWord = await (await item.getType('text/html')).text()},
            }});""")
            structures = {}
            titres_isoles = {'singleton': 'Placenta singleton', 'bcba_separes': 'BCBA / Placentas séparés',
                             'bcba_fusionnes': 'BCBA / Placentas fusionnés', 'mcba': 'MCBA', 'mcma': 'MCMA'}
            for type_examen, titre in types:
                for configuration, libelle in configurations:
                    with self.subTest(parcours=type_examen, configuration=configuration):
                        numero = f'DEMO-{type_examen.upper()}-{configuration.upper()}'
                        page.goto(url)
                        page.locator('#btnNouveau').wait_for()
                        page.locator('#operateur').fill('TEST')
                        page.locator('#btnNouveau').click()
                        dialogue = page.get_by_role('dialog')
                        dialogue.get_by_label('Numéro de dossier').fill(numero)
                        dialogue.get_by_label(titre, exact=True).check()
                        dialogue.get_by_role('button', name='Créer le dossier').click()
                        page.locator('#ficheNum', has_text=numero).wait_for()
                        isole = type_examen == 'placenta_isole'
                        ancien_administratif = isole and configuration == 'singleton'
                        self.assertEqual(page.locator('[data-o=m_autopsie]').count(), 0 if isole else 1)
                        self.assertEqual(page.locator('[data-o=m_administratif]').count(), 0 if isole else 1)
                        if isole:
                            expect(page.locator('[data-o=m_placenta]')).to_have_class('onglet on')
                        if not isole or ancien_administratif:
                            document = {'dossier': numero, 'module': 'administratif', 'schema_version': '0.3.0',
                                        'module_version': '1.0.0', 'operateur': 'TEST',
                                        'issue': {'terme_sa': 27 if ancien_administratif else 28},
                                        'atcd_mat': {'fdr_autre_detail': 'Source administrative'},
                                        'atcd_obs': {'facteurs_precedents': {'diabete_equilibre_regime': True}}}
                            self.assertTrue(page.request.post(f'{url}/api/saisie', data=document).ok)
                        if ancien_administratif:
                            historique = {'resume': 'Résumé historique fictif', 'grossesses': [{'date_debut': '2020-01-03'}],
                                          'facteurs_precedents': {'diabete_non_equilibre_regime': True}}
                            document = {'dossier': numero, 'module': 'placenta', 'schema_version': '0.1.0',
                                        'module_version': '1.7.1', 'operateur': 'TEST', 'sections': [],
                                        'renseignements_cliniques': {'atcd_obs': historique}}
                            self.assertTrue(page.request.post(f'{url}/api/saisie', data=document).ok)
                        self.ouvrir_placenta(page, configuration, libelle)
                        frame = page.frame_locator('iframe[title="Examen placentaire"]')
                        singleton = configuration == 'singleton'
                        monochorial = configuration in ('mcba', 'mcma')
                        garder_autre = configuration != 'mcma'
                        champ = '#p1_macro_01'
                        frame.locator('#dossier[readonly]').wait_for()
                        titre_attendu = titres_isoles[configuration] if isole else (
                            'Placenta' if singleton else 'Placenta gémellaire')
                        self.assertEqual(frame.locator('h1').evaluate('(e) => e.firstChild.textContent.trim()'),
                                         titre_attendu)
                        titres_cliniques = ['Identité', 'Circuit du prélèvement', 'Grossesse actuelle',
                                            'Antécédents médicaux', 'Facteurs de risque de la grossesse en cours']
                        self.assertEqual(frame.locator('#renseignementsCliniques h2').all_text_contents(),
                                         [f'{n:02}{titre}' for n, titre in enumerate(titres_cliniques, 2)] if isole else [])
                        self.assertEqual(frame.locator('#sections h2 .n').all_text_contents(),
                                         ['07','08','09'] if isole else ['02','03','04'])
                        if isole:
                            terme = frame.locator('#clin_issue_terme_sa')
                            expect(terme).to_have_value('27' if ancien_administratif else '')
                            terme.fill('28')
                            self.verifier_grossesse_isolee(frame, singleton, garder_autre)
                        expect(frame.locator('#p1_terme_sa')).to_have_text('28 SA')
                        structure = frame.locator('#sections :is(input,textarea,select)').evaluate_all(
                            '(es) => es.map(e => [e.id, e.type])')
                        if isole:
                            self.assertEqual(structure, structures[configuration])
                        else:
                            structures[configuration] = structure
                        frame.locator(champ).fill('220')
                        frame.locator('#p1_conditions_masse').select_option('fraiche_paree')
                        frame.locator('#p1_micro_01_2').check()
                        if monochorial:
                            self.assertTrue(frame.get_by_text('Les conclusions spécifiques').is_visible())
                            self.assertEqual(frame.locator('#conclusion input').count(), 0)
                            frame.locator('#pcordon_2_releve_cordon_longueur').fill('32')
                        else:
                            frame.locator('#conclusion').get_by_label('eutrophique', exact=True).check()
                            if not singleton:
                                frame.locator('#p2_macro_01').fill('230')
                        if singleton:
                            self.assertIn('estimé', frame.locator('#p1_resultatsPercentilesPlacenta').inner_text())
                        self.assertEqual(frame.locator('.ihc-placenta').count(), 1 if singleton or monochorial else 2)
                        ihc = frame.locator('#p1_immunohistochimie')
                        ihc.get_by_text('Ajouter un anticorps', exact=True).click()
                        recherche = ihc.get_by_role('searchbox')
                        expect(recherche).to_be_focused()
                        recherche.fill('CD15')
                        ihc.get_by_role('button', name='CD15', exact=True).click()
                        ihc.get_by_label('Précisions — CD15').fill('Observation fictive')
                        with page.expect_response(lambda r: r.url.endswith('/api/saisie') and r.request.method == 'POST') as rep:
                            frame.locator('#hubSave').click()
                        self.assertTrue(rep.value.ok, rep.value.text())
                        if isole:
                            self.assertEqual(page.request.get(f'{url}/api/dossiers/{numero}').json()['statut'], 'complet')
                        if ancien_administratif:
                            reponse = page.request.get(f'{url}/api/saisie/{numero}/administratif')
                            self.assertEqual(reponse.json()['issue']['terme_sa'], 27)
                            reponse = page.request.get(f'{url}/api/saisie/{numero}/placenta').json()
                            stocke = reponse['renseignements_cliniques']['atcd_obs']
                            self.assertEqual({cle: stocke[cle] for cle in historique}, historique)
                        page.goto(url)
                        page.locator('#q').fill(numero)
                        page.locator(f'[data-num="{numero}"]').click()
                        self.ouvrir_placenta(page, configuration, libelle)
                        if not singleton:
                            frame.locator('#configuration:enabled').wait_for()
                            self.assertEqual(frame.locator('#configuration').input_value(), configuration)
                        expect(frame.locator(champ)).to_have_value('220')
                        self.assertEqual(frame.locator('h1').evaluate('(e) => e.firstChild.textContent.trim()'),
                                         titre_attendu)
                        expect(frame.locator('#p1_terme_sa')).to_have_text('28 SA')
                        expect(frame.locator('#p1_conditions_masse')).to_have_value('fraiche_paree')
                        self.assertTrue(frame.locator('#p1_micro_01_2').is_checked())
                        self.assertEqual(frame.locator('#p1_immunohistochimie').get_by_label('Précisions — CD15').input_value(),
                                         'Observation fictive')
                        if isole:
                            expect(frame.locator('#clin_atcd_obs_fcf')).to_have_value('2')
                            expect(frame.locator('#clin_grossesse_facteurs_diabete_equilibre_regime')).to_be_checked()
                            expect(frame.locator('#clin_grossesse_facteurs_diabete_non_equilibre_regime')).not_to_be_checked()
                            expect(frame.locator('#clin_grossesse_facteurs_autre_detail')).to_have_value('Facteur fictif')
                            self.assertEqual(frame.locator('#clin_grossesse_facteurs_autre_detail').is_visible(), garder_autre)
                            if not singleton:
                                expect(frame.locator('#clin_jumeau_1_poids_naissance')).to_have_value('310')
                                expect(frame.locator('#clin_jumeau_2_poids_naissance')).to_have_value('320')
                                expect(frame.locator('#clin_jumeau_1_sexe')).to_have_value('M')
                                expect(frame.locator('#clin_jumeau_2_sexe')).to_have_value('F')
                        page.locator('[data-o=cr]').click()
                        gabarit = ('placenta' if singleton else 'placenta_gemellaire') if isole else 'complet'
                        page.locator('#crGabarit').select_option(gabarit)
                        if isole:
                            self.assertEqual(page.locator('#crGabarit option').count(), 1)
                            refuse = page.request.post(f'{url}/api/dossiers/{numero}/cr', data={'gabarit': 'complet'})
                            self.assertEqual(refuse.status, 400)
                        page.locator('#btnGenererCr').click()
                        rapport = page.locator('#crPre')
                        texte = rapport.inner_text()
                        self.assertIn('220 g', texte)
                        self.assertIn('Conditions de pesée : Pièce fraîche parée.', texte)
                        self.assertIn('L’amnios est cubique.', texte)
                        self.assertIn('CD15 — Observation fictive.', texte)
                        if monochorial:
                            self.assertIn('32 cm', texte)
                            self.assertNotIn('Le placenta est eutrophique', texte)
                        elif not singleton:
                            self.assertIn('230 g', texte)
                        if isole:
                            self.assertIn('Terme : 28 SA', texte)
                            self.assertIn('Antécédents FCF : 2', texte)
                            self.assertIn('Facteurs de risque de la grossesse en cours — '
                                          'diabète gestationnel équilibré sous régime, tabac', texte)
                            self.assertEqual('Autre : Facteur fictif' in texte, garder_autre)
                            self.assertNotIn('non équilibré sous régime', texte)
                            self.assertNotIn('Grossesse précédente', texte)
                            self.assertNotIn('grossesses précédentes', texte)
                            self.assertNotIn('Résumé historique fictif', texte)
                            self.assertNotIn('Autopsie', texte)
                            self.assertNotIn('neuropathologique', texte)
                        else:
                            self.assertIn('Facteurs de risque des grossesses précédentes — '
                                          'diabète gestationnel équilibré sous régime.', texte)
                        page.get_by_role('button', name='Copier', exact=True).click()
                        page.wait_for_function('window.copieWord?.includes("220 g")')
            self.assertEqual(erreurs, [])
            navigateur.close()

    def verifier_grossesse_isolee(self, frame, singleton, garder_autre):
        prefixe = ['clin_issue'] if singleton else ['clin_jumeau_1', 'clin_jumeau_2']
        self.assertEqual(frame.locator('.jumeau-clinique').count(), 0 if singleton else 2)
        paires = [('clin_atcd_obs_gestite', 'clin_atcd_obs_parite'),
                  ('clin_issue_type_issue', 'clin_issue_voie'),
                  ('clin_atcd_obs_fcf', 'clin_atcd_obs_fcs'),
                  *((f'{p}_poids_naissance', f'{p}_sexe') for p in prefixe)]
        for gauche, droite in paires:
            boite_g = frame.locator(f'#{gauche}').bounding_box()
            boite_d = frame.locator(f'#{droite}').bounding_box()
            self.assertAlmostEqual(boite_g['y'], boite_d['y'], delta=1)
            self.assertGreater(boite_d['x'], boite_g['x'] + boite_g['width'])
        if not singleton:
            for cle in ('poids_naissance', 'sexe'):
                j1 = frame.locator(f'#clin_jumeau_1_{cle}').bounding_box()
                j2 = frame.locator(f'#clin_jumeau_2_{cle}').bounding_box()
                self.assertAlmostEqual(j1['x'], j2['x'], delta=1)
                self.assertAlmostEqual(j1['width'], j2['width'], delta=1)
        for index, p in enumerate(prefixe, 1):
            frame.locator(f'#{p}_poids_naissance').fill(str(300 + index * 10))
            frame.locator(f'#{p}_sexe').select_option('M' if index == 1 else 'F')
        frame.locator('#clin_atcd_obs_fcf').fill('2')
        facteurs = frame.locator('#clin_grossesse_facteurs')
        equilibre = facteurs.get_by_label('Diabète gestationnel équilibré sous régime', exact=True)
        non_equilibre = facteurs.get_by_label('Diabète gestationnel non équilibré sous régime', exact=True)
        equilibre.click()
        non_equilibre.click()
        expect(equilibre).not_to_be_checked()
        non_equilibre.click()
        expect(non_equilibre).not_to_be_checked()
        equilibre.click()
        facteurs.get_by_label('Tabac', exact=True).check()
        facteurs.get_by_label('Alcool', exact=True).check()
        facteurs.get_by_label('Alcool', exact=True).uncheck()
        autre = facteurs.get_by_label('Autre', exact=True)
        detail = facteurs.get_by_label('Préciser le facteur de risque')
        expect(detail).to_be_hidden()
        autre.click()
        detail.fill('Facteur fictif')
        autre.click()
        expect(detail).to_be_hidden()
        if garder_autre:
            autre.click()
            expect(detail).to_have_value('Facteur fictif')

    def ouvrir_placenta(self, page, configuration, libelle):
        page.locator('[data-o=m_placenta]').click()
        self.assertEqual(page.locator('#panneau .choix-parcours button').all_text_contents(),
                         ['Grossesse singleton', 'Grossesse gémellaire'])
        if configuration != 'singleton':
            page.get_by_role('button', name='Grossesse gémellaire', exact=True).click()
        page.get_by_role('button', name=libelle, exact=True).click()
