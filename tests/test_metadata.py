import hashlib
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from tools import cache, metadata, phase2


GROUP = 'org.example'
VERSION = '1.2.3-egov.2'
MODULE = GROUP, 'core', VERSION
BOM = GROUP, 'example-bom', VERSION
PINS = {MODULE: {'v1'}, BOM: {'v1'}}
JARS = {MODULE: {'status': 'found'}, BOM: {'status': 'not-applicable'}}
ROW = {'license': '', 'license_url': '', 'scm': ''}
PARENT = f'''<parent><groupId>{GROUP}</groupId><artifactId>parent</artifactId>
             <version>{VERSION}</version><relativePath>../pom.xml</relativePath></parent>'''
CORE = f'<groupId>{GROUP}</groupId><artifactId>core</artifactId><version>{VERSION}</version>'


def project(body):
    return f'''<project xmlns="{phase2.NS['']}"><modelVersion>4.0.0</modelVersion>
               {body}</project>'''.encode()


def validate(body, gav=MODULE, row=ROW):
    metadata.validate(ET.fromstring(project(body)), gav, row, PINS, JARS)


class MetadataTests(unittest.TestCase):
    def test_only_omitted_group_and_version_can_come_from_a_complete_parent(self):
        for body, error in ((PARENT + '<artifactId>core</artifactId><version/>', 'version'),
                            (PARENT + CORE + '<version>1</version>', '중복'),
                            (PARENT.replace('<artifactId>parent</artifactId>', '') + CORE, 'artifactId'),
                            (PARENT.replace('parent</artifactId>', 'core</artifactId>') + CORE, 'parent'),
                            (PARENT + CORE.replace(VERSION, '1.2.3-egov.1'), '좌표'),
                            (PARENT + PARENT + CORE, 'parent')):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, error):
                validate(body)

    def test_rejects_wrong_model_and_packaging_even_with_matching_gav(self):
        with self.assertRaisesRegex(ValueError, 'modelVersion'):
            metadata.validate(ET.fromstring(project(CORE).replace(b'4.0.0</model', b'4.1.0</model')),
                              MODULE, ROW, PINS, JARS)
        with self.assertRaisesRegex(ValueError, 'packaging'):
            validate(CORE + '<packaging>pom</packaging>')
        with self.assertRaisesRegex(ValueError, 'packaging'):
            validate(CORE.replace('core', 'example-bom'), BOM)

    def test_direct_declarations_must_match_even_when_digest_was_updated(self):
        for field in ROW:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                validate(CORE, row={**ROW, field: 'not declared'})
        with self.assertRaisesRegex(ValueError, 'Implementation_Version'):
            validate(CORE + '<properties><nebula_Implementation_Version>1.2.3</nebula_Implementation_Version></properties>')

    def test_bom_cannot_drop_duplicate_retype_or_reversion_members(self):
        bom = CORE.replace('core', 'example-bom') + '<packaging>pom</packaging>'
        dependency = f'<dependency>{CORE}</dependency>'
        for deps, error in (('', '누락'), (dependency * 2, '중복'),
                            (dependency.replace(VERSION, '1.2.3'), '버전'),
                            (dependency.replace('</dependency>', '<type>pom</type></dependency>'), '형식'),
                            (dependency.replace('</dependency>', '<scope>import</scope></dependency>'), '형식')):
            with self.subTest(deps=deps), self.assertRaisesRegex(ValueError, error):
                validate(f'{bom}<dependencyManagement><dependencies>{deps}</dependencies></dependencyManagement>', BOM)

    def test_registered_other_release_is_not_an_aligned_direct_dependency(self):
        previous = GROUP, 'other', '1.2.3-egov.1'
        dep = CORE.replace('core', previous[1]).replace(VERSION, previous[2])
        xml = project(f'{CORE}<dependencies><dependency>{dep}</dependency></dependencies>')
        with self.assertRaisesRegex(ValueError, '직접 의존성'):
            metadata.validate(ET.fromstring(xml), MODULE, ROW, {**PINS, previous: {'v1'}},
                              {**JARS, previous: {'status': 'found'}})

    def test_cache_reports_all_failures_by_coordinate_without_following_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            raw = project(PARENT + '<artifactId>core</artifactId>')
            digest = hashlib.sha256(raw).hexdigest()
            poms = {key: {**ROW, 'sha256': digest} for key in PINS}
            path = root / cache.Pin(MODULE, '.pom', digest).relative
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)

            def failures():
                return list(metadata.mismatches(root, dict(reversed(PINS.items())), poms, JARS))

            self.assertEqual(failures(), [(BOM, '캐시 누락')])
            path.write_bytes(raw + b'\n')
            self.assertEqual(failures(), [(MODULE, 'POM SHA-256 불일치'), (BOM, '캐시 누락')])
            target = root / 'real.pom'
            target.write_bytes(raw)
            path.unlink()
            path.symlink_to(target)
            self.assertEqual(failures(), [(MODULE, '캐시 읽기 실패'), (BOM, '캐시 누락')])
