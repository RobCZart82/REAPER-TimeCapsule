import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from reaper_timecapsule.core import make_backup, preview_backup, verify_backup, restore_backup, preview
from reaper_timecapsule.reapack_profile import parse_profile


class InventoryAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / 'profile'
        self.source.mkdir()
        self.archive = self.root / 'snapshot.zip'

    def backup(self, menu):
        (self.source / 'reaper-menu.ini').write_text('[Floating MIDI toolbar 1]\n' + menu)
        make_backup(self.source, self.archive)
        return verify_backup(self.archive)['inventory']['midi_workflow']['validation']

    def test_mixed_case_midi_inputs(self):
        guid = 'a' * 32
        (self.source / 'Reaper-KB.ini').write_text(f'ACT 1 32060 "{guid}" "Test" 40001')
        (self.source / 'REAPER-MENU.ini').write_text(f'[MIDI piano roll context]\nitem_0=_{guid} Test')
        make_backup(self.source, self.archive)
        for report in (preview(self.source), verify_backup(self.archive)):
            midi = report['inventory']['midi_workflow']
            self.assertTrue(midi['custom_actions_saved'])
            self.assertTrue(midi['custom_toolbar_settings_saved'])
            self.assertEqual(midi['validation']['resolved_menu_references'], 1)

    def test_extension_count(self):
        result = self.backup(''.join(f'item_{i}=_EXT_{i} Test\n' for i in range(125)))
        self.assertEqual(result['issue_counts']['extension_commands'], 125)
        self.assertEqual(len(result['unverified_extension_commands']), 100)
        self.assertTrue(result['truncated_issue_details']['extension_commands'])

    def test_icons(self):
        icons = self.source / 'Data/toolbar_icons'
        icons.mkdir(parents=True)
        png = Path('reaper_timecapsule/assets/timecapsule-32.png').read_bytes()
        (icons / 'ok.png').write_bytes(png)
        (icons / 'bad.png').write_bytes(png[:32] + bytes([png[32] ^ 1]) + png[33:])
        (icons / 'empty.png').touch()
        menu = ''.join(f'item_{i}=41101 Test\nicon_{i}={name}.png\n'
                       for i, name in enumerate(('ok', 'empty', 'missing', 'bad')))
        report = self.backup(menu)['toolbar_icon_dependencies']
        self.assertEqual(report['saved_icons_available'], 1)
        self.assertEqual(report['issue_count'], 3)
        self.assertIn('invalid-png-header', [i['reason'] for i in report['issues'] if i['button'] == 3])
        self.assertEqual(report, preview(self.source)['inventory']['midi_workflow']['validation']['toolbar_icon_dependencies'])

    def test_long_number(self):
        report = self.backup('item_0=' + '9' * 5000 + ' Bad\nitem_1=41101 Good\n')
        self.assertEqual(report['parse_problems'][0]['line'], 2)
        self.assertEqual(len(report['unverified_numeric_commands']), 1)

    def test_metadata(self):
        make_backup(self.source, self.archive)
        manifest = verify_backup(self.archive)
        for change in (dict(omitted=None), dict(omitted=[{}]), dict(created_utc=42)):
            with zipfile.ZipFile(self.archive, 'w') as z:
                z.writestr('manifest.json', json.dumps({**manifest, **change}))
            for fn, args in ((verify_backup, ()), (preview_backup, ()), (restore_backup, (self.root / 'out',))):
                with self.assertRaises(ValueError):
                    fn(self.archive, *args)

    def test_minimal_legacy_metadata(self):
        make_backup(self.source, self.archive)
        manifest = verify_backup(self.archive)
        del manifest['created_utc'], manifest['omitted']
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr('manifest.json', json.dumps(manifest))
        self.assertIsNone(preview_backup(self.archive)['created_utc'])
        self.assertEqual(preview_backup(self.archive)['omitted'], {})

    def test_long_section(self):
        section = '9' * 5000
        (self.source / 'reaper-kb.ini').write_text(
            f'ACT 1 {section} "{"a"*32}" "Bad" 41101\n'
            f'SCR 1 {section} RS{"a"*40} "Bad" "bad.lua"\n')
        report = self.backup('item_0=41101 Good\n')
        self.assertEqual([x['line'] for x in report['parse_problems']], [1, 2])

    def test_versions(self):
        path = self.source / 'reapack.ini'
        for version, expected in (('', 'parsed'), ('version=4', 'parsed'), ('version=5', 'unsupported'),
                                  ('version=bad', 'partial')):
            path.write_text(f'[general]\n{version}\n[remotes]\nsize=0\n')
            self.assertEqual(parse_profile(path)['status'], expected)
