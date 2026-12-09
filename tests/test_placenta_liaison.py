# SPDX-License-Identifier: CC-BY-NC-SA-4.0
"""Protection des données lors du partage de mesures entre les trames."""
import base64
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import shutil
import subprocess
import unittest
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hub/app'))
import ingest
from placenta_liaison import LIBELLES
from serveur import creer_app


class LiaisonPlacenta(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='liaison-placenta-');self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);ingest.arborescence(self.base)
        cx,_=ingest.ouvrir(self.base/'hub.sqlite');ingest.migrer(cx,ROOT/'hub/app/migrations',bavard=False);cx.close()
        self.client=creer_app(self.base,ROOT).test_client()
        self.admin={'module':'administratif','schema_version':'0.3.0','module_version':'2.1.0','dossier':'TEST-LIAISON','issue':{'terme_sa':28}}
        self.assertEqual(self.client.post('/api/saisie',json=self.admin).status_code,200)
        image=io.BytesIO();Image.new('RGB',(3,3),(20,90,80)).save(image,format='PNG');raw=image.getvalue()
        self.macro={'module':'macro_placenta','schema_version':'0.2.0','module_version':'1.1.1','dossier':'TEST-LIAISON','operateur':'TEST','conditions_masse':'fraiche_paree',
                    'sections':[{'id':'paree','champs':{'masse':90}},{'id':'cordon','champs':{'remarques':'Conserver ceci'}}],
                    'photos':[{'key':'etiquette','bytes':len(raw),'data_base64':base64.b64encode(raw).decode()}]}
        self.assertEqual(self.client.post('/api/saisie',json=self.macro).status_code,200)
        self.doc={'module':'placenta','schema_version':'0.1.0','module_version':'1.1.0','dossier':'TEST-LIAISON','operateur':'TEST','conditions_masse':'fraiche_paree',
                  'sections':[{'id':'macroscopie','champs':{'macro_01':'214,0','macro_02':'Transcription historique','champ_futur':'Conserver'}},{'id':'conclusion','champs':{'conclusion_01':'eutrophique'}}]}

    def get(self,module):
        return self.client.get('/api/saisie/TEST-LIAISON/'+module).json

    def versions(self):
        return self.client.get('/api/dossiers/TEST-LIAISON/placenta-liaison').json['versions']

    def test_application_copiee_reste_importable(self):
        app=self.base/'copie avec espaces'/'hub'/'app'
        shutil.copytree(ROOT/'hub/app',app,ignore=shutil.ignore_patterns('__pycache__','.venv','python'))
        code = (f'import json, sys; sys.path.insert(0, {str(app)!r}); '
                'import serveur, placenta_liaison; print(json.dumps(placenta_liaison.LIBELLES))')
        r=subprocess.run([sys.executable,'-I','-c',code],capture_output=True,text=True,cwd=self.base)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertEqual(json.loads(r.stdout), LIBELLES)

    def test_cliches_inconnus_historique_et_conflit_atomique(self):
        before=self.versions();self.doc['liaison_versions']=before
        self.assertEqual(self.client.post('/api/saisie',json=self.doc).status_code,200)
        macro=self.client.get('/api/saisie/TEST-LIAISON/macro_placenta?cliches=1').json
        self.assertEqual(macro['photos'],self.macro['photos'])
        self.assertEqual(macro['sections'][1],self.macro['sections'][1])
        self.assertEqual(macro['sections'][0]['champs']['masse'],214)
        saved=self.get('placenta')
        self.assertEqual(saved['sections'][0]['champs']['macro_02'],'Transcription historique')
        self.assertEqual(saved['resultats_placentaires']['position_percentile'],'P50')
        # Une tentative utilisant l'ancien instantané ne change aucun module.
        self.doc['sections'][0]['champs']['macro_01']='140'
        r=self.client.post('/api/saisie',json=self.doc)
        self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(self.get('placenta'),saved)
        self.assertEqual(self.client.get('/api/saisie/TEST-LIAISON/macro_placenta?cliches=1').json,macro)
        history=self.client.get('/api/dossiers/TEST-LIAISON').json['historique']
        self.assertTrue(any(d['module']=='macro_placenta' for d in history))

    def test_reprise_inverse_conserve_transcription_et_cle_inconnue(self):
        self.assertEqual(self.client.post('/api/saisie',json=self.doc).status_code,200)
        macro=self.client.get('/api/saisie/TEST-LIAISON/macro_placenta?cliches=1').json
        macro['sections'][0]['champs']['masse']=321
        self.assertEqual(self.client.post('/api/saisie',json=macro).status_code,200)
        saved=self.get('placenta');ch=saved['sections'][0]['champs']
        self.assertEqual(ch['macro_01'],'321');self.assertEqual(ch['macro_02'],'Transcription historique');self.assertEqual(ch['champ_futur'],'Conserver')
        self.assertEqual(saved['sections'][1],self.doc['sections'][1])
        self.assertEqual(saved['resultats_placentaires']['position_percentile'],'P90')

    def test_reponses_libres_non_numeriques_ne_suppriment_pas_mesures(self):
        self.doc['sections'][0]['champs']['macro_01']='non pesé'
        self.assertEqual(self.client.post('/api/saisie',json=self.doc).status_code,200)
        self.assertEqual(self.get('macro_placenta')['sections'][0]['champs']['masse'],90)
        self.assertIsNone(self.get('placenta')['resultats_placentaires']['position_percentile'])
        self.assertEqual(self.get('placenta')['sections'][0]['champs']['macro_01'],'non pesé')

    def test_terme_clinique_sans_terme_administratif(self):
        numero = 'TEST-PLACENTA-ISOLE'
        administratif = dict(self.admin, dossier=numero, issue={'terme_sa': None, 'terme_j': ''})
        doc = dict(self.doc, dossier=numero, terme_sa=25, renseignements_cliniques={
            'issue': {'terme_sa': '28', 'terme_j': '3', 'poids_naissance': '900'},
            'grossesse': {'facteurs': {'diabete_gestationnel': True}},
        })
        doc['sections'][0]['champs']['macro_01'] = 180
        self.assertEqual(self.client.post('/api/saisie', json=administratif).status_code, 200)
        self.assertEqual(self.client.post('/api/saisie', json=doc).status_code, 200)
        saisie = self.client.get(f'/api/saisie/{numero}/placenta').json
        self.assertEqual(saisie['resultats_placentaires']['terme_sa'], 28)
        for gabarit in ('placenta', 'complet'):
            with self.subTest(gabarit=gabarit):
                rapport = self.client.post(f'/api/dossiers/{numero}/cr', json={'gabarit': gabarit})
                self.assertEqual(rapport.status_code, 200)
                texte = rapport.json['texte']
                for valeur in ('28 SA + 3 j', 'P31,6 estimé', '900 g', 'diabète gestationnel'):
                    self.assertIn(valeur, texte)
                self.assertNotIn('25 SA', texte)

    def test_cr_jumeaux_sans_constatations_implicites(self):
        numero = 'TEST-CR-BCBA'
        doc = {
            'dossier': numero, 'module': 'placenta_gemellaire', 'module_version': '1.0.0', 'schema_version': '0.1.0',
            'operateur': 'TEST', 'configuration': 'bcba_separes',
            'renseignements_cliniques': {'jumeaux': [{'poids_naissance': 1200}, {'poids_naissance': 1500}]},
            'configurations': {'bcba_separes': {
                'placenta_1': {'percentile_automatique': True, 'macroscopie': {
                    'macro_01': 150, 'macro_02': 'Calcul historique', 'releve_inclusion_blocs': 3}},
                'placenta_2': {'percentile_automatique': False, 'macroscopie': {'macro_01': 220, 'macro_02': 'P15'}},
            }},
        }
        self.assertEqual(self.client.post('/api/saisie', json=doc).status_code, 200)
        for gabarit in ('placenta_gemellaire', 'complet'):
            with self.subTest(gabarit=gabarit):
                rapport = self.client.post(f'/api/dossiers/{numero}/cr', json={'gabarit': gabarit})
                self.assertEqual(rapport.status_code, 200)
                texte = rapport.json['texte']
                for valeur in ('Jumeau 1 — poids de naissance : 1200 g.', 'Jumeau 2 — poids de naissance : 1500 g.',
                               'Percentile placentaire renseigné : P15.', 'Inclusion partielle en 3 blocs.'):
                    self.assertIn(valeur, texte)
                for valeur in ('Calcul historique', 'Nombre total de blocs', 'technique HES', 'Microscopie'):
                    self.assertNotIn(valeur, texte)


if __name__=='__main__':unittest.main()
