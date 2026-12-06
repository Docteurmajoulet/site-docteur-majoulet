"""Tests de sitemap_images (SEO-IMG-2026-12-06) : python3 -m unittest discover -s _tests -p 'test_*.py'"""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sitemap_images as si

XML = '''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url>
        <loc>https://docteurmajoulet.com/</loc>
        <lastmod>2026-12-01</lastmod>
    </url>
    <url>
        <loc>https://docteurmajoulet.com/fiche</loc>
        <lastmod>2026-12-01</lastmod>
    </url>
</urlset>'''

PAGE = ('<picture><source srcset="/img/fo-1200.webp"><img src="/img/fo-800.jpg" alt="Fond d’œil"></picture>'
        '<img src="DMLA-120.webp" alt=""><img src="/img/deco.jpg" alt="">'
        '<!-- <img src="/img/ancienne.jpg" alt="x"> --><img src="/img/fo-800.jpg" alt="Le même cliché, repris">')


class SitemapImages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); r = self.root = self.tmp.name
        os.makedirs(os.path.join(r, 'img'))
        open(os.path.join(r, 'img', 'fo-800.jpg'), 'w').close()
        open(os.path.join(r, 'index.html'), 'w', encoding='utf-8').write('<p>Sans image</p>')
        open(os.path.join(r, 'fiche.html'), 'w', encoding='utf-8').write(PAGE)

    def tearDown(self): self.tmp.cleanup()

    def test_images_de_contenu_seulement(self):
        self.assertEqual(si.page_images(self.root, 'fiche'), ['https://docteurmajoulet.com/img/fo-800.jpg'])

    def test_sync_puis_controle(self):
        self.assertEqual(len(si.diverges(self.root, XML)), 1)
        new = si.sync(XML, self.root)
        self.assertIn(si.NS, new)
        self.assertEqual(new.count('<image:loc>'), 1)
        self.assertEqual(si.diverges(self.root, new), [])
        self.assertEqual(si.sync(new, self.root), new)   # idempotent

    def test_image_retiree_de_la_page(self):
        new = si.sync(XML, self.root)
        open(os.path.join(self.root, 'fiche.html'), 'w', encoding='utf-8').write('<p>Plus de cliché</p>')
        self.assertTrue(any('en trop' in e for e in si.diverges(self.root, new)))
        self.assertNotIn('<image:image>', si.sync(new, self.root))

    def test_fichier_absent(self):
        new = si.sync(XML, self.root)
        os.remove(os.path.join(self.root, 'img', 'fo-800.jpg'))
        self.assertTrue(any('absente du dépôt' in e for e in si.diverges(self.root, new)))


if __name__ == '__main__':
    unittest.main()
