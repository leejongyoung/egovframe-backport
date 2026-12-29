import unittest
from xml.etree import ElementTree as ET

from tools import dependency_trees as trees


class DependencyTreesTest(unittest.TestCase):
    def test_losing_versions_and_duplicates_retain_their_parents(self):
        graph = trees.maven_tree(trees.MAVEN_ROOT + r'''
+- g:a:jar:1:test
|  +- (g:b:jar:1:test - omitted for conflict with 2)
|  \- g:c:jar:3:test (version managed from 2)
\- g:b:jar:2:test
   \- (g:c:jar:3:test - version managed from 2; omitted for duplicate)
''')
        self.assertEqual(graph['g:a:1', 'g:b:2']['candidate'], '1')
        self.assertEqual({parent for parent, target in graph if target == 'g:c:3'}, {'g:a:1', 'g:b:2'})
        self.assertNotIn(('g:a:1', 'g:b:1'), graph)

    def test_missing_winner_and_truncated_paths_are_not_valid_trees(self):
        for line in ('+- (g:a:jar:1:test - omitted for conflict with 2)', '|  +- g:a:jar:1:test'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                trees.maven_tree(trees.MAVEN_ROOT + '\n' + line)

    def test_identical_jar_sets_do_not_hide_request_or_path_drift(self):
        jars = {'g:a:1', 'g:b:2', 'g:c:1'}
        mvn = trees.maven_tree(trees.MAVEN_ROOT + r'''
+- g:a:jar:1:test
|  \- (g:b:jar:2:test - version managed from 1; omitted for duplicate)
+- g:c:jar:1:test
\- g:b:jar:2:test
''')
        requests = {('root', ga): '' for ga in ('g:a', 'g:b', 'g:c')}
        requests['g:a:1', 'g:b'] = '1'
        gr = {key: {'requested': '', 'reasons': ['REQUESTED']} for key in mvn}
        gr['g:a:1', 'g:b:2'] = {'requested': '1', 'reasons': ['FORCED']}
        clean = trees.compare(mvn, gr, requests, [], jars)
        self.assertEqual(clean['issues'], [])
        self.assertEqual(clean['changedRequests'], 1)
        changed = {**mvn, ('g:a:1', 'g:b:2'): {'candidate': '2', 'note': 'version managed from 3'}}
        self.assertIn('Maven 요청 불일치', trees.compare(changed, gr, requests, [], jars)['issues'][0])
        gr['g:a:1', 'g:b:2']['requested'] = '3'
        self.assertIn('요청 불일치', trees.compare(mvn, gr, requests, [], jars)['issues'][0])
        gr['g:c:1', 'g:b:2'] = gr.pop(('g:a:1', 'g:b:2'))
        self.assertEqual(len(trees.compare(mvn, gr, requests, [], jars)['issues']), 2)

    def test_platform_constraints_are_not_jar_edges(self):
        def edge(parent, requested, selected, constraint=False):
            return {'from': parent, 'requested': requested, 'selected': selected, 'constraint': constraint,
                    'reasons': ['CONSTRAINT', 'FORCED']}

        data = {'edges': [edge('root', 'g:bom:2', 'g:bom:2'), edge('g:bom:2', 'g:a:2', 'g:a:2', True),
                          edge('root', 'g:a:', 'g:a:2')]}
        edges, constraints = trees.gradle_tree(data, {'g:bom:2'})
        self.assertEqual(set(edges), {('root', 'g:a:2')})
        self.assertEqual(constraints[0]['from'], 'g:bom:2')

    def test_wildcard_exclusion_is_path_local_and_optional_rule_is_inactive(self):
        pom = ET.fromstring('''<project xmlns="http://maven.apache.org/POM/4.0.0">
          <dependencies><dependency><groupId>g</groupId><artifactId>retry</artifactId>
            <exclusions><exclusion><groupId>s</groupId><artifactId>*</artifactId></exclusion></exclusions>
          </dependency><dependency><groupId>g</groupId><artifactId>other</artifactId><optional>true</optional>
            <exclusions><exclusion><groupId>*</groupId><artifactId>core</artifactId></exclusion></exclusions>
          </dependency></dependencies></project>''')
        _, rules, _ = trees.declarations({'g:integration:1': pom}, 'line51')
        edges = {('root', 's:core:2'), ('g:integration:1', 'g:retry:1')}
        active, inactive = trees.exclusions(edges, rules)
        self.assertTrue(active['active'])
        self.assertEqual(active['violations'], [])
        self.assertFalse(inactive['active'])
        edges.update({('g:retry:1', 'g:helper:1'), ('g:helper:1', 's:core:2')})
        self.assertEqual(trees.exclusions(edges, rules)[0]['violations'], ['s:core:2'])
