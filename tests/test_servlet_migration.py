import tempfile
import unittest
from pathlib import Path

from tools import servlet_migration as migration


class ServletMigrationTest(unittest.TestCase):
    def test_only_code_not_comments_literals_or_qualified_suffixes(self):
        source = r'''
            /** {@link jakarta.servlet.Filter} */
            // import javax.servlet.*;
            String message = "\" /* javax.servlet.Filter */";
            char quote = '\'';
            String example = """
                import jakarta.servlet.Servlet;
                """;
            import org.example.javax.servlet.Servlet;
            import myjakarta.servlet.Servlet;
            import javax /* old */ .servlet
                .http.HttpServletRequest;
            import static jakarta.servlet.RequestDispatcher.*;
            class Sender extends javax.mail.Authenticator { }
        '''
        self.assertEqual(list(migration.references(source)), [
            ('imports', 'javax.servlet.http.HttpServletRequest'),
            ('imports', 'jakarta.servlet.RequestDispatcher.*'),
            ('qualified', 'javax.mail.Authenticator'),
        ])

    def test_se_and_unrelated_names_are_not_migration_targets(self):
        for name, group in {
            'javax.annotation.processing.Processor': 'SE:javax.annotation',
            'javax.annotation.Resource': 'javax.annotation',
            'javax.transaction.xa.XAResource': 'SE:javax.transaction',
            'javax.sql.DataSource': 'SE:javax.sql',
            'javax.xml.namespace.QName': 'SE:javax.xml',
            'javax.xml.parsers.DocumentBuilderFactory': 'SE:javax.xml',
            'javax.xml.bind.annotation.XmlRootElement': 'javax.xml.bind',
            'javax.xml.ws.Endpoint': 'javax.xml.ws',
            'javax.cache.CacheManager': 'other:javax.cache',
            'javax.servletx.Filter': 'other:javax.servletx',
            'jakarta.activation.DataSource': 'jakarta.activation',
        }.items():
            with self.subTest(name=name):
                self.assertEqual(migration.family(name), group)

    def test_count_removed_and_added_counterparts_only_at_same_path(self):
        def declarations(*names):
            return {'imports': list(names)}

        old, new = 'javax.servlet.Filter', 'jakarta.servlet.Filter'
        before = {
            'changed': declarations(old, 'javax.servlet.*', 'javax.sql.DataSource'),
            'original': declarations(old),
            'mixed': declarations(old, new),
            'retained': declarations(old),
            'inline': {'qualified': [old]},
        }
        after = {
            'changed': declarations(new, 'jakarta.servlet.Servlet', 'jakarta.sql.DataSource'),
            'moved': declarations(new),
            'mixed': declarations(new),
            'retained': declarations(old, new),
            'inline': declarations(new),
        }
        pairs = migration.changed_imports(before, after)
        self.assertEqual(pairs['paths'], {'changed': declarations(old)})
        self.assertEqual(pairs['families'], {'javax.servlet': {'files': 1, 'imports': 1}})

    def test_production_and_test_do_not_merge_same_name_or_ignore_unclassified_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {
                'mvc/src/main/java/example/A.java': 'import javax.servlet.Filter; import javax.servlet.FilterChain;',
                'mvc/src/main/java/example/B.java': 'class B {}',
                'mvc/src/test/java/example/A.java': 'class A { jakarta.activation.DataSource data; }',
                'mvc/src/main/resources/config.xml': 'javax.servlet.Filter',
            }
            for path, text in files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text, encoding='utf-8')
            scopes = migration.inventory(root, files)
            self.assertEqual(scopes['main']['java_files'], 2)
            self.assertEqual(scopes['main']['families'], {'javax.servlet': {'files': 1, 'imports': 2}})
            self.assertEqual(scopes['test']['families'], {'jakarta.activation': {'files': 1, 'qualified': 1}})
            with self.assertRaisesRegex(ValueError, 'Java 소스'):
                migration.inventory(root, ['generated/A.java'])

    def test_selects_managed_activation_not_direct_servlet_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            pom = Path(tmp) / 'pom.xml'
            pom.write_text('''<project xmlns="http://maven.apache.org/POM/4.0.0">
                <properties><api.version>2.1.4</api.version></properties>
                <dependencyManagement><dependencies><dependency>
                    <groupId>jakarta.activation</groupId><artifactId>jakarta.activation-api</artifactId>
                    <version>${api.version}</version>
                </dependency></dependencies></dependencyManagement>
                <dependencies><dependency>
                    <groupId>javax.servlet</groupId><artifactId>javax.servlet-api</artifactId>
                    <version>4.0.1</version>
                </dependency></dependencies>
            </project>''', encoding='utf-8')
            self.assertEqual(migration.managed_apis(pom), {'jakarta.activation:jakarta.activation-api': '2.1.4'})
