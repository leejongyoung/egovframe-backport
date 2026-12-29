import unittest

from tools import module_manifest, origins, phase2, provenance


class ModuleManifestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.pins, cls.tables = provenance.checked_tables(phase2.ROOT)
        cls.row = next(row for row in phase2.rows(origins.LEDGER, origins.FIELDS)
                       if row['revision_check'] == 'match')
        cls.key = tuple(cls.row[k] for k in phase2.GAV)

    def export(self, *rows):
        return module_manifest.modules({self.key: self.pins[self.key]}, self.tables, rows)

    def test_every_module_once_with_its_own_three_file_pins_and_all_runtime_tags(self):
        doc = module_manifest.manifest()
        keys = [tuple(item[k] for k in phase2.GAV) for item in doc['modules']]
        self.assertEqual(keys, sorted(key for key in self.pins if not key[1].endswith('-bom')))
        for key, item in zip(keys, doc['modules']):
            self.assertEqual(item['tags'], sorted(self.pins[key]))
            self.assertTrue(set(item['tags']) <= doc['runtime_poms'].keys())
            for kind, suffix in (('pom', '.pom'), ('source', '-sources.jar'), ('binary', '.jar')):
                pin = self.tables[suffix][key]
                self.assertEqual((item[kind]['url'], item[kind]['sha256']), (pin['url'], pin['sha256']))
        shared = next(item for item in doc['modules'] if len(item['tags']) > 1)
        self.assertEqual(shared['source']['implementation_version'], 'not-declared')
        self.assertEqual(shared['binary']['implementation_version'], shared['version'])
        self.assertIsNone(shared['source']['revision'])
        self.assertEqual(shared['revision_check'], 'insufficient')

    def test_matching_declarations_are_not_build_proof(self):
        item, = self.export(self.row)
        for name in ('pom', 'source', 'binary'):
            self.assertEqual(item[name]['revision'], self.row['pom_revision'])
        self.assertEqual(item['revision_check'], 'match')
        self.assertEqual(item['assessment'], 'insufficient-evidence')
        partial, = self.export(dict(self.row, source_revision='', revision_check='insufficient'))
        self.assertIsNone(partial['source']['revision'])
        self.assertEqual(partial['pom']['revision'], self.row['pom_revision'])

    def test_missing_duplicate_and_unregistered_origins(self):
        with self.assertRaisesRegex(ValueError, '누락'):
            self.export()
        with self.assertRaisesRegex(ValueError, '중복'):
            self.export(self.row, self.row)
        with self.assertRaisesRegex(ValueError, '미등록'):
            self.export(dict(self.row, artifact='different'))

    def test_conflicts_and_unsupported_claims_stop_export(self):
        for changes in ({'tags': ''}, {'scm': 'not-declared'}, {'source_version': '1.2.3'},
                        {'binary_version': ''}, {'pom_revision': 'HEAD'}, {'source_revision': 'f' * 40},
                        {'jar_revision': ''}, {'revision_check': 'insufficient'},
                        {'assessment': 'reproduced'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.export(dict(self.row, **changes))
