from io import BytesIO
from struct import pack
import unittest
from zipfile import ZipFile

from verification.transition.portal import jakarta


def utf8(value):
    return pack('>BH', 1, len(value)) + value


def consumer(descriptor):
    # public abstract class Consumer { @PostConstruct public abstract void call(...); }
    pool = (utf8(b'Consumer') + pack('>BH', 7, 1) + utf8(b'java/lang/Object') + pack('>BH', 7, 3)
            + utf8(b'call') + utf8(descriptor) + utf8(b'RuntimeVisibleAnnotations')
            + utf8(b'Ljakarta/annotation/PostConstruct;')
            + utf8(b'Ljavax/persistence/Entity;') + pack('>BH', 8, 9)
            + utf8(b'[Ljakarta/servlet/Filter;') + pack('>BH', 7, 11))
    return (pack('>IHHH', 0xcafebabe, 0, 61, 13) + pool + pack('>6H', 0x421, 2, 4, 0, 0, 1)
            + pack('>4H', 0x401, 5, 6, 1) + pack('>HI4H', 7, 6, 1, 8, 0, 0))


class PortalJakartaTest(unittest.TestCase):
    def test_typed_references_not_literals_or_similarly_named_packages(self):
        code = consumer(b'(ILjavax/servlet/http/HttpServletRequest;Ljavax/sql/DataSource;'
                        b'Lorg/example/Ljakarta/servlet/Fake;)V')
        refs = jakarta.references(code, 'Consumer')
        self.assertEqual(refs, {'javax/servlet/http/HttpServletRequest', 'javax/sql/DataSource',
                                'jakarta/annotation/PostConstruct', 'jakarta/servlet/Filter'})
        self.assertEqual({name for name in refs if jakarta.LEGACY.match(name)},
                         {'javax/servlet/http/HttpServletRequest'})

    def test_truncation_and_wrong_owner_are_not_a_clean_result(self):
        data = consumer(b'()V')
        with self.assertRaisesRegex(ValueError, '잘림'):
            jakarta.references(data[:-1], 'Consumer')
        with self.assertRaisesRegex(ValueError, '경로와 선언'):
            jakarta.references(data, 'Other')

    def test_jdk17_selects_only_declared_multi_release_overrides(self):
        for multi, expected in [('false', 'javax/servlet/Servlet'), ('true', 'jakarta/servlet/Servlet')]:
            with self.subTest(multi=multi), BytesIO() as content:
                with ZipFile(content, 'w') as jar:
                    jar.writestr('META-INF/MANIFEST.MF', f'Manifest-Version: 1.0\r\nMulti-Release: {multi}\r\n')
                    for version, api in [(17, 'jakarta'), (0, 'javax'), (21, 'javax'), (9, 'javax')]:
                        root = f'META-INF/versions/{version}/' if version else ''
                        jar.writestr(root + 'Consumer.class', consumer(f'(L{api}/servlet/Servlet;)V'.encode()))
                with ZipFile(content) as jar:
                    _, selected = jakarta.effective_classes(jar)['Consumer']
                    refs = jakarta.references(jar.read(selected), 'Consumer')
                    self.assertEqual({ref for ref in refs if ref.endswith('/Servlet')}, {expected})

    def test_repackaged_container_or_annotation_definitions_do_not_pass(self):
        annotation = 'jakarta.annotation-api-3.0.0.jar'
        for name in ('jakarta/servlet/http/HttpServlet', 'javax/servlet/Filter', 'jakarta/el/ELContext',
                     'jakarta/websocket/Endpoint', 'org/apache/catalina/Context', 'jakarta/annotation/Resource'):
            with self.subTest(name=name):
                issues = list(jakarta.packaging_issues('renamed.jar', [name], annotation))
                self.assertIn('renamed.jar!' + name, issues[0])
        self.assertEqual(list(jakarta.packaging_issues(annotation, ['jakarta/annotation/Resource'], annotation)), [])
        self.assertEqual(list(jakarta.packaging_issues('other.jar', ['javax/transaction/xa/XAResource',
            'javax/annotation/processing/Filer', 'javax/xml/parsers/SAXParser', 'javax/servletx/Foo'], annotation)), [])
