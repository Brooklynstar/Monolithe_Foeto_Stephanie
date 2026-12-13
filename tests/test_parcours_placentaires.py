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
            self.assertEqual(client.put(f'/api/dossiers/{numero}/configuration-placenta',
                                        json={'configuration': 'bcba_separes'}).status_code, 200)
            export = client.get(f'/api/dossiers/{numero}/export.json')
            self.assertEqual(export.json['type_examen'], 'placenta_isole')
            self.assertEqual(export.json['configuration_placenta'], 'bcba_separes')
            self.assertEqual(export.json['saisies'], [])
            self.assertEqual(client.post(f'/api/dossiers/{numero}/cr', json={}).status_code, 400)
            document = {'dossier': numero, 'module': 'placenta_gemellaire', 'module_version': '1.0.0',
                        'schema_version': '0.1.0', 'configuration': 'bcba_separes', 'operateur': 'TEST'}
            incompatible = {**document, 'type_examen': 'foetopathologique'}
            self.assertEqual(client.post('/api/saisie', json=incompatible).status_code, 422)
            autre_configuration = {**document, 'configuration': 'mcma'}
            self.assertEqual(client.post('/api/saisie', json=autre_configuration).status_code, 422)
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
                    d = cx.execute('SELECT type_examen, placenta_actif, configuration_placenta FROM dossiers WHERE numero=?',
                                   (identifiant,)).fetchone()
                    self.assertEqual(d['type_examen'], 'placenta_isole')
                    self.assertEqual(d['placenta_actif'], paquet['placenta_actif'])
                    self.assertEqual(d['configuration_placenta'], 'bcba_separes')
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
                            historique = {'fcf': '7', 'resume': 'Résumé historique fictif',
                                          'grossesses': [{'date_debut': '2020-01-03'}],
                                          'facteurs_precedents': {'diabete_non_equilibre_regime': True}}
                            document = {'dossier': numero, 'module': 'placenta', 'schema_version': '0.1.0',
                                        'module_version': '1.7.1', 'operateur': 'TEST', 'sections': [],
                                        'renseignements_cliniques': {'atcd_obs': historique}}
                            self.assertTrue(page.request.post(f'{url}/api/saisie', data=document).ok)
                        if not isole:
                            admin = navigateur.new_page()
                            try:
                                admin.goto(f'{url}/modules/administratif?dossier={numero}&operateur=TEST')
                                admin.wait_for_function(f'dossier === "{numero}" && document.querySelector("#f_terme_sa").value === "28"')
                                self.verifier_antecedents(admin, 'f_')
                                self.assertEqual(admin.locator('#sec_issue h2 .n').inner_text(), '04')
                                admin.locator('#sec_issue #f_fcs').select_option('1')
                                admin.locator('#sec_issue #f_ivg').fill('2')
                                with admin.expect_response(lambda r: r.url.endswith('/api/saisie') and r.request.method == 'POST') as rep:
                                    admin.locator('#hubSave').click()
                                self.assertTrue(rep.value.ok, rep.value.text())
                                admin.reload()
                                expect(admin.locator('#f_fcs')).to_have_value('1')
                                expect(admin.locator('#f_ivg')).to_have_value('2')
                            finally:
                                admin.close()
                        self.ouvrir_placenta(page, configuration, libelle)
                        frame = page.frame_locator('iframe[title="Examen placentaire"]')
                        singleton = configuration == 'singleton'
                        masse_commune = configuration not in ('singleton', 'bcba_separes')
                        garder_autre = configuration != 'mcma'
                        champ = '#p1_macro_01'
                        frame.locator('#dossier[readonly]').wait_for()
                        self.verifier_navigation(page, frame, isole)
                        titre_attendu = titres_isoles[configuration]
                        self.assertEqual(frame.locator('h1').evaluate('(e) => e.firstChild.textContent.trim()'),
                                         titre_attendu)
                        expect(frame.get_by_label('Configuration', exact=True)).to_have_count(0)
                        self.assertEqual(page.request.get(f'{url}/api/dossiers/{numero}').json()['configuration_placenta'],
                                         configuration)
                        conflit = page.request.put(f'{url}/api/dossiers/{numero}/configuration-placenta',
                                                   data={'configuration': 'bcba_separes' if singleton else 'singleton'})
                        self.assertEqual(conflit.status, 409)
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
                            if configuration in ('mcba', 'mcma'):
                                self.assertEqual(structures['bcba_fusionnes'], structure)
                        self.ouvrir_section(frame, '#macroscopie')
                        frame.locator(champ).fill('220')
                        frame.locator('#p1_conditions_masse').select_option('fraiche_paree')
                        self.ouvrir_section(frame, '#microscopie')
                        frame.locator('#p1_micro_01_2').check()
                        self.ouvrir_section(frame, '#conclusion')
                        conclusion = frame.locator('#conclusion')
                        if singleton:
                            conclusion.get_by_label('eutrophique', exact=True).check()
                            self.assertEqual(conclusion.locator('.conclusion-jumeau').count(), 0)
                            expect(conclusion.get_by_label('Conclusion globale', exact=True)).to_have_count(0)
                        else:
                            j1 = conclusion.locator('.conclusion-jumeau').filter(has_text='Conclusion jumeau 1')
                            j2 = conclusion.locator('.conclusion-jumeau').filter(has_text='Conclusion jumeau 2')
                            autre_j1 = j1.get_by_label('Autre', exact=True)
                            autre_j2 = j2.get_by_label('Autre', exact=True)
                            globale = conclusion.get_by_label('Conclusion globale', exact=True)
                            signature = '(es) => es.map(e => [e.type, e.value])'
                            self.assertEqual(j1.locator('input').evaluate_all(signature), j2.locator('input').evaluate_all(signature))
                            j1.get_by_label('eutrophique', exact=True).check()
                            j2.get_by_label('hypotrophique', exact=True).check()
                            expect(j1.get_by_label('hypotrophique', exact=True)).not_to_be_checked()
                            expect(j2.get_by_label('eutrophique', exact=True)).not_to_be_checked()
                            cadre_global = conclusion.locator('#g_conclusion_globale')
                            self.assertEqual(cadre_global.evaluate('(e) => getComputedStyle(e).borderTopStyle'), 'solid')
                            position_j2 = autre_j2.bounding_box()
                            self.assertGreater(cadre_global.bounding_box()['y'],
                                               position_j2['y'] + position_j2['height'] + 12)
                            textes = [] if configuration == 'mcma' else [
                                'Commentaire individuel fictif A', 'Commentaire individuel fictif B',
                                'Synthèse fictive\nDeuxième ligne fictive',
                            ]
                            for champ_texte, valeur in zip((autre_j1, autre_j2, globale), textes):
                                champ_texte.fill(valeur)
                        if masse_commune:
                            membrane = frame.locator('#micro_membrane_interamniotique')
                            attendu_membrane = {
                                'bcba_fusionnes': 'Deux amnios, avec interposition de chorion',
                                'mcba': 'Deux amnios, sans interposition de chorion',
                                'mcma': 'Absence de membrane interamniotique',
                            }[configuration]
                            proposition = membrane.get_attribute('placeholder')
                            self.assertIn(attendu_membrane, proposition)
                            expect(membrane).to_have_value('')
                            frame.get_by_role('button', name='Reprendre la proposition').click()
                            expect(membrane).to_have_value(proposition)
                            membrane.fill(proposition + ' Observation fictive.')
                            frame.locator('#p2_micro_01_5').check()
                            frame.locator('#pterritoire_1_macro_01').fill('100')
                            frame.locator('#pterritoire_2_macro_01').fill('120')
                            frame.locator('#pterritoire_2_macro_03').fill('19')
                            frame.locator('#pterritoire_2_releve_cordon_longueur').fill('32')
                            frame.locator('#pterritoire_1_reperage_cordon_0').check()
                            frame.locator('#pterritoire_2_reperage_cordon_1').check()
                            frame.locator('#pterritoire_1_releve_remarques_tranches').fill('Tranche fictive J1')
                            frame.locator('#pterritoire_2_releve_remarques_tranches').fill('Tranche fictive J2')
                            frame.locator('#p1_reception').fill('Réception fictive')
                            frame.locator('#blocs_apres_fixation').fill('7')
                            conclusion.get_by_label('Masse placentaire eutrophique', exact=True).check()
                            if configuration == 'mcma':
                                expect(frame.locator('#p1_resultatsPercentilesPlacenta td').last).to_have_text('—')
                            else:
                                expect(frame.locator('#p1_resultatsPercentilesPlacenta td').last).to_have_text('< P10')
                        elif not singleton:
                            frame.locator('#p2_macro_01').fill('230')
                        if singleton:
                            self.assertIn('estimé', frame.locator('#p1_resultatsPercentilesPlacenta').inner_text())
                        self.assertEqual(frame.locator('.ihc-placenta').count(), 1 if singleton else 2)
                        ihc = frame.locator('#p1_immunohistochimie')
                        ihc.get_by_text('Ajouter un anticorps', exact=True).click()
                        recherche = ihc.get_by_role('searchbox')
                        expect(recherche).to_be_focused()
                        recherche.fill('CD15')
                        ihc.get_by_role('button', name='CD15', exact=True).click()
                        ihc.get_by_label('Précisions — CD15').fill('Observation fictive')
                        if masse_commune:
                            ihc_j2 = frame.locator('#p2_immunohistochimie')
                            ihc_j2.get_by_text('Ajouter un anticorps', exact=True).click()
                            ihc_j2.get_by_role('searchbox').fill('CD15')
                            ihc_j2.get_by_role('button', name='CD15', exact=True).click()
                            ihc_j2.get_by_label('Précisions — CD15').fill('Observation propre à J2')
                        with page.expect_response(lambda r: r.url.endswith('/api/saisie') and r.request.method == 'POST') as rep:
                            frame.locator('#hubSave').click()
                        self.assertTrue(rep.value.ok, rep.value.text())
                        export = page.request.get(f'{url}/api/dossiers/{numero}/export.json').json()
                        if not singleton:
                            placenta = next(s for s in export['saisies'] if s['module'] == 'placenta_gemellaire')
                            attendues = {
                                'j1': {'conclusion_01': ['eutrophique']},
                                'j2': {'conclusion_01': ['hypotrophique']},
                            }
                            if textes:
                                attendues['j1']['autre'], attendues['j2']['autre'], attendues['globale'] = textes
                            if masse_commune:
                                attendues['masse'] = 'Masse placentaire eutrophique'
                            self.assertEqual(placenta['configurations'][configuration]['conclusions'], attendues)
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
                        self.ouvrir_placenta(page, configuration, libelle, reouverture=True)
                        expect(frame.get_by_label('Configuration', exact=True)).to_have_count(0)
                        expect(frame.locator(champ)).to_have_value('220')
                        self.assertEqual(frame.locator('h1').evaluate('(e) => e.firstChild.textContent.trim()'),
                                         titre_attendu)
                        expect(frame.locator('#p1_terme_sa')).to_have_text('28 SA')
                        expect(frame.locator('#p1_conditions_masse')).to_have_value('fraiche_paree')
                        self.assertTrue(frame.locator('#p1_micro_01_2').is_checked())
                        self.assertEqual(frame.locator('#p1_immunohistochimie').get_by_label('Précisions — CD15').input_value(),
                                         'Observation fictive')
                        if singleton:
                            expect(conclusion.get_by_label('eutrophique', exact=True)).to_be_checked()
                        else:
                            expect(j1.get_by_label('eutrophique', exact=True)).to_be_checked()
                            expect(j2.get_by_label('hypotrophique', exact=True)).to_be_checked()
                            for champ_texte, valeur in zip((autre_j1, autre_j2, globale), textes or ['', '', '']):
                                expect(champ_texte).to_have_value(valeur)
                        if isole:
                            expect(frame.locator('#clin_atcd_obs_fcs')).to_have_value('1')
                            expect(frame.locator('#clin_atcd_obs_ivg')).to_have_value('2')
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
                        if masse_commune:
                            self.verifier_masse_commune(texte, proposition, configuration)
                        elif not singleton:
                            self.assertIn('230 g', texte)
                        self.assertNotIn('Antécédents FCF', texte)
                        if not singleton:
                            self.verifier_conclusions(texte, textes)
                        if isole:
                            self.assertIn('Terme : 28 SA', texte)
                            self.assertIn('Antécédents FCS : 1', texte)
                            self.assertIn('Antécédents IVG : 2', texte)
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
                            self.assertRegex(texte, r'(?:Antécédents|ATCD) FCS : 1')
                            self.assertRegex(texte, r'(?:Antécédents d’|ATCD )IVG : 2')
                            self.assertIn('Facteurs de risque des grossesses précédentes — '
                                          'diabète gestationnel équilibré sous régime.', texte)
                        page.get_by_role('button', name='Copier', exact=True).click()
                        page.wait_for_function('window.copieWord?.includes("220 g")')
                        if not singleton:
                            texte_word = page.evaluate("""() => {
                                const doc = new DOMParser().parseFromString(window.copieWord, "text/html");
                                const placenta = doc.querySelector(".placenta-gemellaire-word");
                                if (!placenta?.style.fontFamily.includes("Cambria") ||
                                    placenta.style.textAlign !== "justify") throw new Error("Style Word placentaire absent");
                                doc.querySelectorAll("br").forEach(saut => saut.replaceWith("\\n"));
                                return doc.body.textContent;
                            }""")
                            self.verifier_conclusions(texte_word, textes)
                            if masse_commune:
                                self.verifier_masse_commune(texte_word, proposition, configuration)
                        page.evaluate('delete window.copieWord')
                        if configuration == 'mcma':
                            self.ouvrir_placenta(page, configuration, libelle, reouverture=True)
                            expect(frame.locator(champ)).to_have_value('220')
                            frame.locator(champ).fill('221')
                            page.locator('#btnNouveau').click()
                            dialogue = page.get_by_role('dialog')
                            suivant = numero + '-SUIVANT'
                            dialogue.get_by_label('Numéro de dossier').fill(suivant)
                            dialogue.get_by_label(titre, exact=True).check()
                            page.once('dialog', lambda avertissement: avertissement.dismiss())
                            dialogue.get_by_role('button', name='Créer le dossier').click()
                            expect(dialogue).to_be_visible()
                            expect(frame.locator(champ)).to_have_value('221')
                            self.assertEqual(page.request.get(f'{url}/api/dossiers/{suivant}').status, 404)
                            page.once('dialog', lambda avertissement: avertissement.accept())
                            dialogue.get_by_role('button', name='Créer le dossier').click()
                            expect(page.locator('#ficheNum')).to_have_text(suivant)
                            self.ouvrir_placenta(page, 'singleton', 'Grossesse singleton')
                            page.locator('#q').fill(numero)
                            page.locator(f'[data-num="{numero}"]').click()
                            self.ouvrir_placenta(page, configuration, libelle, reouverture=True)
                            expect(frame.locator(champ)).to_have_value('220')
                            longueur = frame.locator('#pterritoire_2_releve_cordon_longueur')
                            longueur.fill('33')
                            page.get_by_role('button', name='Changer de configuration', exact=True).click()
                            expect(page.locator('[aria-label="Configurations gémellaires"] button:enabled')).to_have_count(4)
                            expect(page.get_by_role('button', name='Grossesse singleton', exact=True)).to_be_enabled()
                            page.once('dialog', lambda avertissement: avertissement.dismiss())
                            page.get_by_role('button', name='MCBA', exact=True).click()
                            expect(longueur).to_have_value('33')
                            expect(page.get_by_role('button', name='MCMA', exact=True)).to_have_attribute('aria-current', 'true')

                            # La réponse est retenue pour vérifier que le formulaire reste actif
                            # pendant la requête et qu'une saisie concurrente est conservée.
                            adresse = f'{url}/api/dossiers/{numero}/configuration-placenta'
                            attente = []
                            page.route(adresse, lambda route: attente.append(route), times=1)
                            page.once('dialog', lambda avertissement: avertissement.accept())
                            with page.expect_request(adresse):
                                page.get_by_role('button', name='MCBA', exact=True).click()
                            expect(page.locator('#panneau[inert]')).to_have_count(0)
                            self.ouvrir_section(frame, '#macroscopie')
                            longueur.fill('34')
                            attente[0].continue_()
                            page.wait_for_function('!configurationPlacentaEnCours.has(COURANT)')
                            expect(page.get_by_role('button', name='MCMA', exact=True)).to_have_attribute('aria-current', 'true')
                            expect(longueur).to_have_value('34')
                            self.assertEqual(page.request.get(f'{url}/api/dossiers/{numero}').json()['configuration_placenta'],
                                             'mcma')

                            def accepter(avertissement):
                                avertissement.accept()
                            page.on('dialog', accepter)
                            try:
                                page.get_by_role('button', name='MCBA', exact=True).click()
                                expect(page.locator('#ficheNum')).to_have_text(numero)
                                expect(page.get_by_role('button', name='MCBA', exact=True)).to_have_attribute('aria-current', 'true')
                            finally:
                                page.remove_listener('dialog', accepter)
                            expect(frame.locator('h1')).to_contain_text('MCBA')
                            expect(frame.locator('#p1_terme_sa')).to_have_text('28 SA')
                            expect(longueur).to_have_value('34')
                            expect(frame.locator(champ)).to_have_value('220')
                            expect(frame.locator('#micro_membrane_interamniotique')).to_have_value('')
                            self.assertIn('sans interposition de chorion',
                                          frame.locator('#micro_membrane_interamniotique').get_attribute('placeholder'))
                            expect(page.locator('[aria-label="Configurations gémellaires"] button:disabled')).to_have_count(3)
                            page.get_by_role('button', name='Changer de configuration', exact=True).click()
                            page.once('dialog', lambda avertissement: avertissement.accept())
                            page.get_by_role('button', name='Grossesse singleton', exact=True).click()
                            expect(frame.locator('h1')).to_contain_text('Placenta singleton')
                            expect(frame.locator(champ)).to_have_value('')
                            expect(frame.locator('#p1_terme_sa')).to_have_text('28 SA')
                            page.get_by_role('button', name='Changer de configuration', exact=True).click()
                            page.once('dialog', lambda avertissement: avertissement.accept())
                            page.get_by_role('button', name='MCMA', exact=True).click()
                            expect(frame.locator('h1')).to_contain_text('MCMA')
                            expect(longueur).to_have_value('34')
                            expect(frame.locator('#micro_membrane_interamniotique')).to_have_value(
                                proposition + ' Observation fictive.')
            page.route('**/api/trame-placenta-gemellaire?*', lambda route: route.fulfill(json=[]))
            page.goto(f'{url}/modules/placenta_gemellaire?dossier=DEMO-TRAME-ANCIENNE&operateur=TEST')
            expect(page.locator('#etat')).to_contain_text('Le serveur utilise une ancienne trame placentaire.')
            self.assertEqual(erreurs, [])
            navigateur.close()

    def ouvrir_section(self, frame, ancre):
        frame.locator(f'nav a[href="{ancre}"]').click()
        self.assertEqual(frame.locator('body').evaluate('() => location.hash'), ancre)

    def verifier_navigation(self, page, frame, isole):
        expect(page.locator('#panneau[inert]')).to_have_count(0)
        expect(page.get_by_role('button', name='Changer de dossier', exact=True)).to_have_count(0)
        expect(page.get_by_role('button', name='Changer de configuration', exact=True)).to_be_enabled()
        expect(frame.locator('#sections[inert], #renseignementsCliniques[inert]')).to_have_count(0)
        self.ouvrir_section(frame, '#identite')
        frame.locator('#operateur').fill('TEST')
        if isole:
            frame.locator('#clin_identite_nom_mere').fill('NOM FICTIF')
            calendrier = frame.locator('#clin_circuit_date_examen_calendrier')
            frame.locator('[aria-controls="clin_circuit_date_examen_calendrier"]').click()
            expect(calendrier).to_be_visible()
            page.keyboard.press('Escape')
            expect(calendrier).to_be_hidden()
            frame.locator('#clin_atcd_mat_profession').fill('Activité fictive')

    def verifier_conclusions(self, texte, textes):
        debut_j1, debut_j2 = texte.index('Conclusion jumeau 1'), texte.index('Conclusion jumeau 2')
        self.assertRegex(texte[:debut_j1], r'Grossesse gémellaire (?:bichorial|bicorial|monochorial)')
        self.assertIn('eutrophique', texte[debut_j1:debut_j2])
        self.assertNotIn('hypotrophique', texte[debut_j1:debut_j2])
        self.assertIn('hypotrophique', texte[debut_j2:])
        self.assertNotIn('eutrophique', texte[debut_j2:])
        if textes:
            fin_j2 = texte.index('Conclusion globale')
            self.assertIn('Autre : ' + textes[0], texte[debut_j1:debut_j2])
            self.assertIn('Autre : ' + textes[1], texte[debut_j2:fin_j2])
            self.assertIn(textes[2], texte[fin_j2:])
        else:
            self.assertNotIn('Autre :', texte[debut_j1:])
            self.assertNotIn('Conclusion globale', texte)
        self.assertNotIn('Conclusion commune du dossier antérieur', texte)

    def verifier_masse_commune(self, texte, proposition, configuration):
        attendus = ('Masse placentaire commune', 'Territoire jumeau 1', 'Territoire jumeau 2',
                    'Cordon J1', 'Cordon J2', 'Tranches de section en regard de J1',
                    'Tranche fictive J1', 'Tranches de section en regard de J2', 'Tranche fictive J2',
                    '7 blocs après fixation', 'Méthode d’analyse', 'Membrane interamniotique',
                    proposition + ' Observation fictive.', 'Observation propre à J2',
                    'Masse placentaire eutrophique', 'Conclusion jumeau 1', 'Conclusion jumeau 2')
        positions = [texte.index(mention) for mention in attendus]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(texte.count('coloration des coupes suivant la technique HES'), 1)
        self.assertIn('32 cm', texte)
        self.assertIn('Réception fictive', texte)
        self.assertEqual('selon Pinar (1996) : < P10.' in texte, configuration != 'mcma')
        self.assertNotRegex(texte, r'#(?:[sm]\{|\bMACPL)')

    def verifier_antecedents(self, page, prefixe):
        self.assertEqual(page.locator(f'#{prefixe}fcf').count(), 0)
        fcs = page.locator(f'#{prefixe}fcs').bounding_box()
        ivg = page.locator(f'#{prefixe}ivg').bounding_box()
        for mesure in ('y', 'height', 'width'):
            self.assertAlmostEqual(fcs[mesure], ivg[mesure], delta=1)
        self.assertGreater(ivg['x'], fcs['x'] + fcs['width'])

    def verifier_grossesse_isolee(self, frame, singleton, garder_autre):
        prefixe = ['clin_issue'] if singleton else ['clin_jumeau_1', 'clin_jumeau_2']
        self.assertEqual(frame.locator('.jumeau-clinique').count(), 0 if singleton else 2)
        paires = [('clin_atcd_obs_gestite', 'clin_atcd_obs_parite'),
                  ('clin_issue_type_issue', 'clin_issue_voie'),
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
        self.verifier_antecedents(frame, 'clin_atcd_obs_')
        frame.locator('#clin_atcd_obs_fcs').fill('1')
        frame.locator('#clin_atcd_obs_ivg').fill('2')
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

    def ouvrir_placenta(self, page, configuration, libelle, reouverture=False):
        page.locator('[data-o=m_placenta]').click()
        singleton = page.get_by_role('button', name='Grossesse singleton', exact=True)
        gemellaire = page.get_by_role('button', name='Grossesse gémellaire', exact=True)
        if not reouverture:
            expect(singleton).to_be_enabled()
            expect(gemellaire).to_be_enabled()
            if configuration != 'singleton':
                gemellaire.click()
                expect(singleton).to_be_disabled()
                expect(page.locator('[aria-label="Configurations gémellaires"] button:enabled')).to_have_count(4)
            page.get_by_role('button', name=libelle, exact=True).click()
        if configuration != 'singleton':
            expect(singleton).to_be_disabled()
            expect(gemellaire).to_have_attribute('aria-current', 'true')
            expect(page.locator('[aria-label="Configurations gémellaires"] button:disabled')).to_have_count(3)
        else:
            expect(gemellaire).to_be_disabled()
        expect(page.get_by_role('button', name=libelle, exact=True)).to_have_attribute('aria-current', 'true')
