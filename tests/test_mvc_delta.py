import os
import unittest
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from tests.test_validation_delta import attribute, fixture
from tools import mvc_delta as mvc, validation_delta as delta


def java8(**options):
    raw = fixture(**options)
    return raw[:6] + pack('>H', 52) + raw[8:]


class FieldChecksTrialTest(unittest.TestCase):
    def test_fallback_requires_empty_first_jar_and_actual_second_load_for_this_output(self):
        git = '/git/validation.jar'
        center = '/center/validation.jar'
        options = ['-classpath', os.pathsep.join((git, center)), '-d', '/fallback/classes', '/mvc/RteFieldChecks.java']
        loaded = f'[loading ZipFileIndexFileObject[{center}({mvc.priority.MEMBER})]]'
        log = (f'[search path for class files: /jdk/rt.jar,{git},{center}]\n'
               '[parsing started RegularFileObject[/mvc/RteFieldChecks.java]]\n'
               f'{loaded}\n[wrote RegularFileObject[{Path("/fallback/classes/RteFieldChecks.class")}]]\n')

        def selection(text):
            return mvc.trial_trace(text, options, ['RteFieldChecks.class'], git_first=True)

        self.assertEqual(loaded, selection(log))
        for stale in (log.replace(git + ',', ''), log.replace(loaded, loaded.replace(center, git)),
                      log.replace(loaded, loaded.replace('/center/', '/subset/')),
                      log.replace('fallback', 'center'), log.replace('/mvc/', '/other-mvc/')):
            with self.subTest(stale=stale), self.assertRaises(ValueError):
                selection(stale)
        with self.assertRaises(ValueError):
            mvc.trial_trace(log.partition('[wrote')[0], options, [], git_first=True)

    def test_failed_reactor_with_a_supplement_or_stale_mvc_is_not_the_original(self):
        original = {'build': 'FAILURE', 'exit': 1, 'mvc': None, 'selection': ['-pl', ':' + mvc.MVC, '-am'],
                    'validation': {'kind': 'git', 'classes': 0}}
        receipt = {'commit': mvc.recovery43.COMMIT, 'mvc_main_sha256': mvc.mvc43.MAIN_SHA256,
                   'decision': 'HOLD', 'runs': {'original': original}}
        with TemporaryDirectory() as directory:
            work = Path(directory)
            for changed in ({'validation': {'kind': 'git', 'classes': 5}},
                            {'validation': {'kind': 'center', 'classes': 0}},
                            {'selection': ['-pl', ':' + mvc.MVC]}):
                receipt['runs']['original'] = original | changed
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    list(mvc.read_run(work, None, {}, receipt))
            receipt['runs']['original'] = original
            jar = work / 'original/source43' / mvc.mvc43.MODULE / 'target' / mvc.mvc43.JAR
            jar.parent.mkdir(parents=True)
            jar.touch()
            with self.assertRaises(ValueError):
                list(mvc.read_run(work, None, {}, receipt))


class MvcDeltaTest(unittest.TestCase):
    def test_validation_versions_stay_separate_and_unknown_attributes_are_not_assumed_equal(self):
        with self.assertRaises(ValueError):
            delta.sections(java8())
        with self.assertRaises(ValueError):
            mvc.sections(fixture())
        unknown = java8(extra=attribute(9, b'opaque'))
        with self.assertRaises(ValueError):
            mvc.difference(unknown, unknown)

    def test_public_flags_body_and_debug_changes_cannot_mask_one_another(self):
        result = mvc.difference(java8(), java8(flags=10, constants=(9, 8), line=11))
        self.assertEqual([9, 10], result['declarations']['methods']['f()I'])
        self.assertEqual(0, result['members']['control']['public_protected_methods'])
        self.assertEqual(0, result['code']['operations']['f()I']['first_index'])
        self.assertEqual(['f()I'], result['debug']['LineNumberTable'])
        self.assertEqual({'signature': ['f()I'], 'instructions': ['f()I']}, result['method_groups'])
        moved = mvc.difference(java8(), java8(constants=(8, 7), code=b'\x12\x0b\xac'))
        self.assertEqual({'pool_reindex': {'f()I': True}}, moved['code'])

    def test_only_normalized_debug_changes_count_as_debug_only(self):
        wide = b'\x13\x00\x0a\xac'
        self.assertEqual({'debug_only': ['f()I']},
                         mvc.difference(java8(), java8(code=wide, line=12))['method_groups'])
        self.assertEqual({'signature': ['f()I']},
                         mvc.difference(java8(), java8(flags=10, line=12))['method_groups'])
        self.assertEqual({'instructions': ['f()I']},
                         mvc.difference(java8(), java8(constants=(8, 9), line=12))['method_groups'])

    def test_enum_trace_requires_synthetic_helper_and_matching_source_lines(self):
        owner = b'p/EgovSubmitTokenException$Reason'
        helper = ('methods', (1, b'$values'), (1, b'()[L' + owner + b';'))
        init = ('methods', (1, b'<clinit>'), (1, b'()V'))
        right = {'class': (None, 0x4000, (7, (1, owner))),
                 'attribute:SourceFile': {('class',): [(1, b'EgovSubmitTokenException.java')]},
                 'methods': [(8, *init[1:])], 'fields': [(0x4019, (1, b'A'), (1, b'L' + owner + b';'))],
                 'operations': {init: ()}, 'attribute:LineNumberTable': {(*init, 'Code'): [((0, 3), (7, 2))]}}
        left = {**right, 'methods': [*right['methods'], (0x100a, *helper[1:])],
                'operations': {init: (), helper: ()},
                'attribute:LineNumberTable': {**right['attribute:LineNumberTable'], (*helper, 'Code'): [((0, 2),)]}}
        changes = {mvc.label(helper): 'removed',
                   mvc.label(init): {'first_index': 7, 'expanded_body_except_areturn': mvc.label(helper)}}
        with TemporaryDirectory() as work:
            source = Path(work) / 'p/EgovSubmitTokenException.java'
            source.parent.mkdir()
            source.write_text('class EgovSubmitTokenException {\n public enum Reason {\n A();\n }\n}\n')
            trace = mvc.source_trace(Path(work), left, right, changes)
            self.assertEqual({'A': 3}, trace['methods'][mvc.label(init)]['constants'])
            self.assertEqual(2, trace['methods'][mvc.label(helper)]['declaration'])
            left['methods'][-1] = (0x000a, *helper[1:])
            with self.assertRaises(ValueError):
                mvc.source_trace(Path(work), left, right, changes)
            left['methods'][-1] = (0x100a, *helper[1:])
            right['attribute:LineNumberTable'][(*init, 'Code')] = [((0, 3), (8, 2))]
            with self.assertRaises(ValueError):
                mvc.source_trace(Path(work), left, right, changes)

    def test_switch_relocation_compares_keys_default_and_targets_after_ldc_w(self):
        def method(wide, op, key=-1, default=20, case=22):
            load = b'\x13\x00\x0a' if wide else b'\x12\x0a'
            pc = len(load)
            args = pack('>4i', default - pc, key, key, case - pc) if op == 0xaa else pack(
                '>4i', default - pc, 1, key, case - pc)
            code = load + bytes([op]) + bytes(3 - pc) + args + b'\x03\xac\x04\xac'
            return java8(code=code)

        for op in (0xaa, 0xab):
            old = method(False, op)
            widths = mvc.difference(old, method(True, op))['code']
            self.assertEqual({'ldc_width': {'f()I': {'12->13': 1}}}, widths)
            for change in ({'key': 0}, {'default': 22}, {'case': 20}):
                self.assertIn('operations', mvc.difference(old, method(True, op, **change))['code'])

    def test_resolved_invokedynamic_uses_handle_kind_descriptor_and_bootstrap_arguments(self):
        # #1 Utf8, #2 Class, #3 NameAndType, #4 Methodref, #5 MethodHandle,
        # #6 MethodType, #7 InvokeDynamic. BootstrapMethods 번호는 0부터 시작한다.
        raw = (pack('>HBH', 8, 1, 1) + b'C' + pack('>BH', 7, 1) + pack('>BHH', 12, 1, 1)
               + pack('>BHH', 10, 2, 3) + pack('>BBH', 15, 6, 4) + pack('>BH', 16, 1)
               + pack('>BHH', 18, 0, 3))
        with self.assertRaises(ValueError):
            delta.constant_pool(delta.Reader(raw))
        pool = delta.constant_pool(delta.Reader(raw), java8=True)
        code = b'\xba\x00\x07\x00\x00'
        with self.assertRaises(ValueError):
            tuple(delta.instructions(code, pool))
        row, = delta.instructions(code, pool, java8=True)
        body = delta.Reader(pack('>4H', 1, 5, 1, 6))
        bootstrap = mvc.extra_attribute('BootstrapMethods', body, pool)
        original = mvc.operation(*row, {}, bootstrap)
        self.assertEqual((0xba, (((15, 6, pool[4]), ((16, pool[1]),)), pool[3])), original)
        self.assertNotEqual(original, mvc.operation(*row, {}, [(pool[5], (pool[2],))]))

    def test_stack_map_compact_encoding_tracks_uninitialized_offsets(self):
        def decode(data, positions):
            rows = mvc.extra_attribute('StackMapTable', delta.Reader(data), [])
            return tuple(mvc.relocate('StackMapTable', rows, positions))

        narrow = decode(pack('>HBBH', 1, 69, 8, 2), {5: 2, 2: 1})
        wide = pack('>HBHBH', 1, 247, 6, 8, 3)
        self.assertEqual(narrow, decode(wide, {6: 2, 3: 1}))
        self.assertNotEqual(narrow, decode(wide, {6: 2, 3: 0}))

    def test_annotation_and_parameter_indices_do_not_hide_changed_values(self):
        def decode(name, data, pool):
            return mvc.extra_attribute(name, delta.Reader(data), [None, *pool])

        for name, body in [('RuntimeVisibleAnnotations', pack('>4HBH', 1, 1, 1, 2, ord('s'), 3)),
                           ('MethodParameters', pack('>BHH', 1, 3, 0x1000))]:
            old = decode(name, body, ['LType;', 'key', 'x'])
            self.assertNotEqual(old, decode(name, body, ['LType;', 'key', 'y']))
            self.assertEqual(old, decode(name, body.replace(b'\x00\x03', b'\x00\x04'), ['LType;', 'key', 'y', 'x']))

    def test_duplicate_cast_requires_same_type_and_unchanged_tail(self):
        cast = b'\xc0\x00\x02'
        old = java8(code=b'\x01' + cast + b'\x57\x03\xac')
        for extra, suffix, expected in [(cast, 3, 'C'), (cast, 4, None), (b'\xc0\x00\x04', 3, None)]:
            new = java8(code=b'\x01' + cast + extra + bytes([0x57, suffix, 0xac]))
            detail = mvc.difference(old, new)['code']['operations']['f()I']
            self.assertEqual(expected, detail.get('duplicate_checkcast'))
