"""TECH69BD-2026-12-12 : la recopie de cabinet.json dans les pages change les bonnes valeurs, et elles seules."""
import copy, glob, json, os, re, shutil, sys, tempfile, unittest
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ICI)
import cabinet
RACINE = os.path.dirname(ICI)


class Cabinet(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for f in glob.glob(os.path.join(RACINE, '*.html')) + [os.path.join(RACINE, 'nav.js'), os.path.join(RACINE, 'main.css')]: shutil.copy(f, self.tmp)
        self.d = cabinet.donnees(); self.origine = cabinet.donnees

    def tearDown(self):
        cabinet.donnees = self.origine; shutil.rmtree(self.tmp)

    def lire(self, f): return open(os.path.join(self.tmp, f), encoding='utf-8').read()

    def poser(self, d): cabinet.donnees = lambda root=None: copy.deepcopy(d)

    def test_site_conforme(self):
        self.assertEqual(cabinet.controle(self.tmp)[0], [])

    def test_changer_les_valeurs(self):
        d = copy.deepcopy(self.d)
        d['honoraires']['chirurgie_retine_depassement'] = {'seule': 1234, 'combinee': 2345, 'date': '1er mars 2027'}
        d['honoraires']['ipl_seance'] = {'montant': 160, 'date': '2 avril 2027'}
        d['horaires']['lundi_jeudi']['fermeture'] = 19
        d['telephone'] = '01 02 03 04 05'; d['adresse']['rue'] = '12 rue d’Aguesseau'
        self.poser(d)
        self.assertNotEqual(cabinet.controle(self.tmp)[0], [])          # l'écart est vu avant la recopie
        sys.stdout, garde = open(os.devnull, 'w'), sys.stdout
        try: cabinet.ecrire(self.tmp)
        finally: sys.stdout.close(); sys.stdout = garde
        v = self.lire('vitrectomie.html')
        self.assertIn('1&nbsp;234&nbsp;€', v); self.assertIn('2&nbsp;345&nbsp;€', v); self.assertIn('Montants au 1er&nbsp;mars 2027', v)
        self.assertIn('160&nbsp;€ la séance (montant au 2&nbsp;avril 2027)', self.lire('secheresse-oculaire.html'))
        self.assertIn('{ Mon: 19, Tue: 19, Wed: 19, Thu: 19, Fri: 18, Sat: 18 }', self.lire('nav.js'))
        tout = ''.join(self.lire(os.path.basename(f)) for f in glob.glob(os.path.join(self.tmp, '*.html')))
        self.assertNotIn('+33184191166', tout); self.assertNotIn('37 rue d’Aguesseau', tout)
        self.assertIn('a[href="tel:+33102030405"]', self.lire('main.css'))     # le numéro reste masqué cabinet fermé
        self.assertNotIn('84&nbsp;19&nbsp;11&nbsp;66', tout)                  # forme internationale de /en comprise
        self.assertIn('6 square Jouvenet', tout)                         # l'adresse de la clinique ne bouge pas
        self.assertIn('tel:+33140021680', tout)                          # ni les urgences

    def test_montant_non_declare(self):
        p = os.path.join(self.tmp, 'myopie.html'); t = self.lire('myopie.html')
        open(p, 'w', encoding='utf-8').write(t.replace('</article>', '<p>Forfait de 90&nbsp;€.</p></article>', 1))
        self.assertTrue(any('90 ' in e.replace(' ', ' ') and 'myopie' in e for e in cabinet.controle(self.tmp)[0]))


if __name__ == '__main__': unittest.main()
