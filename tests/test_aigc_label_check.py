import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from aigc_label_check.cli import main
from aigc_label_check.linter import lint
from aigc_label_check.spec import CONTAINERS, FIELDS

ROOT = Path(__file__).resolve().parent.parent
BASE = dict(zip(FIELDS, ('1', 'SynthGen-Alpha', 'prod-0001', 'rc1', 'SynthGen-Alpha', 'prod-0001', 'rc2')))


def carrier(value=None, container='png-xmp', location=None):
    return {'container': container, 'location': location if location is not None else CONTAINERS.get(container, ('custom',))[0], 'value': json.dumps(BASE if value is None else value)}


def run_cli(args, data=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        if data is None:
            status = main(args)
        else:
            with patch.object(Path, 'read_bytes', return_value=data):
                status = main(args)
    return status, out.getvalue(), err.getvalue()


class LabelTests(unittest.TestCase):
    def golden(self, name, status, extra=()):
        result = subprocess.run([sys.executable, '-B', '-m', 'aigc_label_check.cli', '--labels', str(ROOT / 'samples' / (name + '.json')), *extra], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (status, (ROOT / 'samples' / (name + '.expected')).read_text(), ''))

    def report(self, value, **kwargs):
        return lint([carrier(value, **kwargs)])[0]

    def fail_cli(self, args, data=None):
        status, out, err = run_cli(args, data)
        self.assertEqual(status, 2)
        self.assertEqual(out, '')
        self.assertEqual(len(err.splitlines()), 1)

    def test_golden_clean_bare_passes(self): self.golden('clean_bare', 0)
    def test_golden_clean_wrapped_passes(self): self.golden('clean_wrapped', 0)
    def test_golden_wrapped_on_bare_container_warns_and_passes(self): self.golden('wrapped_on_bare_container', 0)
    def test_golden_bare_on_wrapped_container_warns_and_passes(self):
        report, status = lint([carrier(BASE, 'png-text')])
        self.assertEqual(status, 0); self.assertIn('expected=wrapped got=bare', report)
    def test_golden_label_4_fails(self): self.golden('bad_label_4', 1)
    def test_golden_charset_space_warns_and_passes(self): self.golden('charset_space', 0)
    def test_golden_missing_propagate_id_fails(self): self.golden('missing_propagate_id', 1)
    def test_golden_multi_and_errors_first_write(self): self.golden('multi_and_errors', 1, ('--first-write',))
    def test_all_eleven_containers_pass_cleanly(self):
        self.assertEqual(len(CONTAINERS), 11)
        for name, (_, form) in CONTAINERS.items():
            with self.subTest(name=name):
                report, status = lint([carrier({'AIGC': BASE} if form == 'wrapped' else BASE, name)])
                self.assertEqual(status, 0); self.assertIn('errors=0 warnings=0', report)
    def test_label_values_1_2_3_valid_and_invalid_strings_fail(self):
        for value in ('1', '2', '3', '4', ''):
            report, status = lint([carrier(dict(BASE, Label=value))])
            self.assertEqual(status, int(value not in ('1', '2', '3')))
            self.assertEqual('label-value' in report, status == 1)
    def test_not_json_invalid_syntax_and_nonstandard_constants(self):
        for value in ('{', 'NaN', 'Infinity', '-Infinity', '\ufeff{}'):
            item = carrier(); item['value'] = value
            self.assertIn('not-json invalid-json', lint([item])[0])
    def test_not_json_duplicate_keys_rejected(self):
        for value in ('{"x":1,"x":2}', '{"x":{"z":1,"z":2}}'):
            item = carrier(); item['value'] = value
            self.assertIn('not-json duplicate-key', lint([item])[0])
    def test_not_object_top_level_primitives_and_arrays(self):
        for value, kind in ((None, 'null'), (True, 'boolean'), (1, 'number'), ('x', 'string'), ([], 'array')):
            item = carrier(); item['value'] = json.dumps(value)
            self.assertIn('not-object got=' + kind, lint([item])[0])
    def test_not_object_malformed_aigc_wrapper(self):
        self.assertIn('wrapper-value-not-object got=array', self.report({'AIGC': []}))
        self.assertIn('wrapper-extra-keys', self.report({'AIGC': {}, 'x': 1}))
    def test_wrapped_double_aigc_not_double_unwrapped(self):
        report = self.report({'AIGC': {'AIGC': BASE}})
        self.assertIn('form=wrapped', report); self.assertIn('unknown-key AIGC', report); self.assertIn('missing-key Label', report)
    def test_empty_bare_and_wrapped_objects_report_all_missing_keys(self):
        for obj in ({}, {'AIGC': {}}):
            report = self.report(obj)
            for key in FIELDS: self.assertIn('missing-key ' + key, report)
    def test_unknown_key_warning_sorted_and_not_type_or_charset_checked(self):
        report = self.report(dict(BASE, z=' ', a=[' ']))
        self.assertLess(report.index('unknown-key a'), report.index('unknown-key z'))
        self.assertNotIn('charset z', report); self.assertNotIn('not-string a', report)
    def test_not_string_all_non_string_json_types(self):
        for val, kind in ((None, 'null'), (False, 'boolean'), (3, 'number'), ([], 'array'), ({}, 'object')):
            self.assertIn('not-string Label got=' + kind, self.report(dict(BASE, Label=val)))
        item = carrier()
        item['value'] = '{"Label":' + '9' * 5000 + '}'
        report, status = lint([item])
        self.assertEqual(status, 1)
        self.assertIn('not-string Label got=number', report)
        self.assertNotIn('not-json', report)
    def test_charset_allowlist_boundaries_and_deduplication(self):
        report = self.report(dict(BASE, ReservedCode1=' !~"\\\x1f\x7f é é'))
        self.assertIn('offending=U+0020,U+005C,U+001F,U+007F,U+00E9', report)
        self.assertEqual(report.count('charset ReservedCode1'), 1)
        self.assertNotIn('charset ReservedCode2', self.report(dict(BASE, ReservedCode2='!~"')))
    def test_multiple_labels_including_invalid_carrier(self):
        item = carrier(); item['value'] = '?'
        report, status = lint([carrier(), item])
        self.assertEqual(status, 1); self.assertIn('multiple-labels carriers=2', report)
    def test_first_write_pass_single_and_double_mismatch_and_skip_missing(self):
        for obj, count in ((BASE, 0), (dict(BASE, PropagateID='x'), 1), (dict(BASE, PropagateID='x', ContentPropagator='x'), 2), ({'Label': '1'}, 0)):
            self.assertEqual(lint([carrier(obj)], True)[0].count('first-write-mismatch'), count)
    def test_unknown_container_skips_location_and_guide_but_lints_value(self):
        report = self.report({}, container='unknown', location='bad')
        self.assertIn('unknown-container unknown', report); self.assertIn('missing-key Label', report)
        self.assertNotIn('wrong-location', report); self.assertNotIn('form-differs', report)
    def test_wrong_location_continues_guide_and_value_checks(self):
        report = self.report({}, container='png-text', location='bad')
        for code in ('wrong-location', 'form-differs-from-guide', 'missing-key'): self.assertIn(code, report)
    def test_empty_carrier_list_passes(self):
        self.assertEqual(lint([]), ('summary status=PASS carriers=0 errors=0 warnings=0\n', 0))
    def test_adversarial_token_formatting_prevents_line_injection(self):
        report = self.report({'bad\nkey': 1}, container='bad\nname')
        self.assertIn('container="bad\\nname"', report); self.assertIn('unknown-key "bad\\nkey"', report)
    def test_cli_missing_labels_option_exits_2(self): self.fail_cli([])
    def test_cli_missing_or_empty_labels_value_exits_2(self):
        for args in (['--labels'], ['--labels='], ['--labels', '--first-write']): self.fail_cli(args)
    def test_cli_duplicate_flags_unknown_flag_and_positional_arg_exit_2(self):
        for args in (['--labels=x', '--labels=y'], ['--first-write', '--first-write'], ['--oops'], ['abc']): self.fail_cli(args)
    def test_cli_help_exits_0(self):
        for flag in ('-h', '--help'):
            status, out, err = run_cli([flag]); self.assertEqual(status, 0); self.assertIn('usage:', out); self.assertEqual(err, '')
            for rest in (['--bogus'], ['positional'], ['--labels'], ['--labels='],
                         ['--labels=x', '--labels=y'], ['--first-write', '--first-write']):
                self.fail_cli([flag] + rest)
    def test_cli_missing_file_and_directory_exit_2(self):
        for path in ('missing-file', '.'): self.fail_cli(['--labels', path])
    def test_outer_labels_invalid_utf8_and_bom_exit_2(self):
        for data in (b'\xff', b'\xef\xbb\xbf[]'): self.fail_cli(['--labels=x'], data)
    def test_outer_labels_invalid_json_constants_and_duplicate_keys_exit_2(self):
        for data in (b'{', b'[NaN]', b'[Infinity]', b'[-Infinity]', b'[{"x":1,"x":2}]'): self.fail_cli(['--labels=x'], data)
    def test_outer_labels_wrong_root_or_carrier_schema_exit_2(self):
        for data in (b'{}', b'[1]', b'[{}]', b'[{"container":"x","location":"x","value":1}]', b'[{"container":"x","location":"x","value":"x","extra":0}]'): self.fail_cli(['--labels=x'], data)
    def test_subprocess_cli_module_invocation_and_no_pycache(self):
        for module in ('aigc_label_check', 'aigc_label_check.cli'):
            result = subprocess.run([sys.executable, '-B', '-m', module, '--labels=samples/clean_bare.json'], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0); self.assertEqual(result.stderr, '')
        self.assertFalse(list(ROOT.rglob('__pycache__')))


if __name__ == '__main__': unittest.main()
