import unittest

from tools import gradle_metadata as metadata, phase2, provenance


class GradleMetadataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, pins, cls.tables = provenance.checked_tables(phase2.ROOT)
        cls.key = metadata.GROUP, 'spring-security-core', '6.5.11-egov.2'
        cls.members = {key for key in pins if key[0] == metadata.GROUP
                       and key[1] != metadata.BOM and key[2] == cls.key[2]}

    def setUp(self):
        group, name, version = self.key
        self.doc = {'formatVersion': '1.1', 'component': {'group': group, 'module': name, 'version': version},
                    'createdBy': {'gradle': {'version': '8.14.5'}}, 'variants': []}
        for label, usage, suffix in [('apiElements', 'java-api', '.jar'), ('runtimeElements', 'java-runtime', '.jar'),
                                     ('sourcesElements', 'java-runtime', '-sources.jar'),
                                     ('javadocElements', 'java-runtime', '-javadoc.jar')]:
            filename = f'{name}-{version}{suffix}'
            attrs = {'org.gradle.usage': usage}
            if suffix == '.jar':
                attrs.update({'org.gradle.category': 'library', 'org.gradle.libraryelements': 'jar',
                              'org.gradle.jvm.version': 17})
            else:
                attrs.update({'org.gradle.category': 'documentation', 'org.gradle.docstype': suffix[1:-4]})
            pin = self.tables[suffix][self.key] if suffix != '-javadoc.jar' else {'sha256': 'a' * 64}
            item = {'name': filename, 'url': filename, 'sha256': pin['sha256'], 'size': int(pin.get('bytes', 100))}
            self.doc['variants'].append({'name': label, 'attributes': attrs, 'files': [item]})
        self.api, self.runtime, self.sources, _ = self.doc['variants']

    def compare(self):
        return metadata.compare(self.doc, self.key, None, self.tables)

    def test_duplicate_source_declaration_must_agree_even_when_first_hash_matches(self):
        files = self.sources['files']
        files.append(files[0].copy())
        result = self.compare()
        self.assertEqual(result['source_entries'], 2)
        self.assertEqual(result['source_sha256'], self.tables['-sources.jar'][self.key]['sha256'])
        files[1]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, '선언 충돌'):
            self.compare()

    def test_each_variant_needs_its_own_file_pin_and_role(self):
        for target, field, value in [(self.runtime['files'][0], 'sha256', '0' * 64),
                                     (self.api['files'][0], 'size', 1),
                                     (self.sources['files'][0], 'url', self.api['files'][0]['url']),
                                     (self.sources['files'][0], 'sha256', self.api['files'][0]['sha256']),
                                     (self.sources['attributes'], 'org.gradle.docstype', 'javadoc'),
                                     (self.runtime['attributes'], 'org.gradle.usage', 'java-api'),
                                     (self.api['attributes'], 'org.gradle.jvm.version', 8),
                                     (self.doc['component'], 'version', '6.5.11-egov.1'),
                                     (self.doc['createdBy']['gradle'], 'version', '7.5.1')]:
            with self.subTest(field=field, value=value):
                old, target[field] = target[field], value
                with self.assertRaises(ValueError):
                    self.compare()
                target[field] = old

    def test_variant_map_must_not_silently_replace_duplicate_names(self):
        self.doc['variants'].append(self.api.copy())
        with self.assertRaisesRegex(ValueError, '중복'):
            self.compare()

    def test_platform_checks_both_constraint_sets_not_just_totals(self):
        self.doc['component']['module'] = metadata.BOM
        key = metadata.GROUP, metadata.BOM, self.key[2]
        self.doc['variants'] = [self.api, self.runtime]
        for item in self.doc['variants']:
            del item['files']
            item['attributes'] = {'org.gradle.category': 'platform',
                                  'org.gradle.usage': item['attributes']['org.gradle.usage']}
            item['dependencyConstraints'] = [{'group': g, 'module': a, 'version': {'requires': v}}
                                             for g, a, v in sorted(self.members)]
        result = metadata.compare(self.doc, key, self.members, self.tables)
        self.assertEqual(result['constraints_per_variant'], len(self.members))
        self.assertNotIn('binary_sha256', result)
        constraints = self.runtime['dependencyConstraints']
        constraints[0] = constraints[1]
        with self.assertRaisesRegex(ValueError, 'BOM 관리 좌표'):
            metadata.compare(self.doc, key, self.members, self.tables)
