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

    def test_mvc_annotation_array_exposes_exception_type_but_not_a_string(self):
        # @ExceptionHandler({ResponseStatusException.class})의 class 값은 CONSTANT_Class가 아니다.
        handler = 'org/springframework/web/bind/annotation/ExceptionHandler'
        error = 'org/springframework/web/server/ResponseStatusException'
        pool = (utf8(b'Advice') + pack('>BH', 7, 1) + utf8(b'java/lang/Object') + pack('>BH', 7, 3)
                + utf8(b'RuntimeVisibleAnnotations') + utf8(f'L{handler};'.encode()) + utf8(b'value')
                + utf8(f'L{error};'.encode()) + utf8(b'Lorg/springframework/web/Fake;') + pack('>BH', 8, 9))
        annotation = pack('>4HBHBH', 1, 6, 1, 7, ord('['), 1, ord('c'), 8)
        data = (pack('>IHHH', 0xcafebabe, 0, 61, 11) + pool + pack('>8HI', 0x21, 2, 4, 0, 0, 0, 1,
                5, len(annotation)) + annotation)
        self.assertEqual(jakarta.references(data, 'Advice', jakarta.APPLICATION), {handler, error})

    def test_war_and_container_have_different_lookup_paths(self):
        servlet = 'jakarta/servlet/http/HttpServletRequest'
        accessor = 'jakarta/servlet/http/HttpSession$Accessor'
        interceptor = 'org/springframework/web/servlet/HandlerInterceptor'
        source = 'javax/sql/DataSource'
        parent = {servlet: 'tomcat.jar'}
        web = {interceptor: 'spring-webmvc.jar', accessor: 'copied-api.jar'}
        issues = []
        matches = jakarta.resolve('war', {servlet, accessor, interceptor, source}, parent, web, {source}, issues)
        self.assertEqual(matches, {servlet: 'container!tomcat.jar', accessor: None,
                                   interceptor: 'war!spring-webmvc.jar', source: 'jdk!java.sql'})
        self.assertEqual(len(issues), 1)
        self.assertIn(accessor, issues[0])
        issues.clear()
        matches = jakarta.resolve('container', {interceptor, servlet}, parent, web, {source}, issues)
        self.assertIsNone(matches[interceptor])
        self.assertIn('WAR에만 존재', issues[0])
        self.assertIn(interceptor, issues[0])

    def test_database_type_must_be_in_platform_not_an_application_jar(self):
        source = 'javax/sql/DataSource'
        issues = []
        self.assertIsNone(jakarta.resolve('war', {source}, {}, {source: 'copied.jar'}, set(), issues)[source])
        self.assertIn(source, issues[0])
        self.assertIn(source, next(jakarta.packaging_issues('copied.jar', [source], 'annotation.jar')))

    def test_framework_scheduler_annotation_does_not_prove_an_application_job(self):
        symbol = 'org/springframework/scheduling/annotation/Scheduled'
        usages = {symbol: ['spring-context.jar!org/springframework/scheduling/annotation/ScheduledAnnotationBeanPostProcessor']}
        self.assertTrue(any(issue.endswith(symbol) for issue in jakarta.missing_edges(usages)))
        usages[symbol].append(jakarta.PORTAL + 'SummaryJob')
        self.assertFalse(any(issue.endswith(symbol) for issue in jakarta.missing_edges(usages)))

    def test_driver_service_must_point_to_a_class_in_its_own_jar(self):
        with BytesIO() as content:
            with ZipFile(content, 'w') as jar:
                jar.writestr(jakarta.DRIVER_SERVICE, 'org.postgresql.Driver # JDBC\n')
            with ZipFile(content) as jar:
                with self.assertRaisesRegex(ValueError, 'JDBC 서비스 구현 클래스 누락'):
                    jakarta.jdbc_drivers(jar, 'postgresql.jar', {'org/h2/Driver': None})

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
