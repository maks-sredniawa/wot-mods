import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import wot

GAME = {
    'gui/panel.py': 'from gui.base import Base\nLIMIT = 5\nclass Panel(Base):\n    def draw(self, x):\n        return x\n'
                    '    def other(self):\n        return 1\n',
    'gui/base.py': 'class Base(object):\n    def _setString(self, i, v):\n        return v\n',
    'gui/__init__.py': '',
    'frameworks/__init__.py': 'from frameworks.model import Model\n',
    'frameworks/model.py': 'class Model(object):\n    def fill(self):\n        return 1\n    def spare(self):\n        return 1\n',
    'Events.py': 'class Events(object):\n    def __init__(self):\n        self.onReady = 1\n        self.onSpare = 1\n'
                 'g_events = Events()\n',
    'plugins.py': 'class Marker(object):\n    def __stick(self):\n        return 1\n',
}
MOD = '''
import importlib
import BigWorld
from Events import g_events
from frameworks import Model
from gui.panel import LIMIT, Panel
PATH = 'plugins'
WHERE = 'gui.panel'


def init():
    g_events.onReady += 1
    Model().fill()
    Panel()._setString(0, '')
    Panel.draw = None
    getattr(importlib.import_module('plugins'), '_Marker__stick')
'''


class CheckTest(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / 'game/res/packages').mkdir(parents=True)
        source = self.root / 'repo/mods/mine/src'
        source.mkdir(parents=True)
        self.mod = source / 'mod.py'
        self.mod.write_text(MOD)
        (source / 'meta.xml').write_text('<root><id>maksforge.mine</id><version>1.0.0</version><name>Mine</name></root>')
        for name, value in [('GAME', self.root / 'game'), ('REPO', self.root / 'repo'), ('KEPT', self.root / 'kept'),
                            ('BASELINE', self.root / 'kept/baseline.json'), ('STAGE', self.root / 'stage')]:
            patch = mock.patch.object(wot, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.game('1.0.0.0', {})
        self.accept()

    def game(self, version, changes, gone=()):
        (self.root / 'game/version.xml').write_text('<version> v.%s #1 </version>' % version)
        files = {name: text for name, text in dict(GAME, **changes).items() if name not in gone}
        plain = self.root / 'plain'
        for name, text in files.items():
            (plain / name).parent.mkdir(parents=True, exist_ok=True)
            (plain / name).write_text(text)
        compiled = subprocess.run([wot.python27(), '-c', 'import json, py_compile, sys\n'
                                   'for name in sys.argv[2:]: py_compile.compile(sys.argv[1] + "/" + name, doraise=True)',
                                   str(plain)] + list(files), capture_output=True, text=True)
        self.assertEqual(compiled.stderr, '')
        with zipfile.ZipFile(wot.scripts_package(), 'w') as package:
            for name in files:
                package.write(plain / (name + 'c'), 'scripts/client/' + name + 'c')

    def accept(self):
        with contextlib.redirect_stdout(io.StringIO()):
            wot.cmd_accept(None)

    def check(self):
        return wot.compare(wot.baseline()['mods'].get('mine'), wot.fingerprints()['mine'])

    def replaced(self, name, old, new):
        self.assertIn(old, GAME[name])
        return {name: GAME[name].replace(old, new)}

    def test_the_same_game_is_the_same(self):
        self.assertEqual(self.check(), ('SAME', []))

    def test_a_part_the_mod_does_not_use_is_only_nearby(self):
        self.game('2', self.replaced('gui/base.py', 'return v', 'return v\n    def new(self):\n        return 2'))
        self.assertEqual(self.check()[0], 'NEARBY')
        self.game('2', self.replaced('Events.py', 'self.onSpare = 1', 'self.onSpare = 2'))
        self.assertEqual(self.check()[0], 'NEARBY')

    def test_a_removed_module_is_broken_and_cannot_be_accepted(self):
        for name in ('Events.py', 'gui/panel.py'):
            self.game('2', {}, gone=[name])
            verdict, lines = self.check()
            self.assertEqual((name, verdict), (name, 'BROKEN'))
            self.assertIn('missing from the game: ' + name[:-3].replace('/', '.'), lines)
            with self.assertRaises(SystemExit):
                self.accept()
        self.assertEqual(wot.baseline()['game'], '1.0.0.0')

    def test_a_removed_module_the_mod_only_names_in_a_string_is_noticed(self):
        self.mod.write_text(MOD.replace("'plugins'", "'gui.plugins'"))
        self.game('1', {'gui/plugins.py': GAME['plugins.py']})
        self.accept()
        self.game('2', {}, gone=['plugins.py'])
        self.assertEqual(self.check(), ('BROKEN', ['missing from the game: gui.plugins']))

    def test_a_removed_name_is_broken(self):
        self.game('2', self.replaced('gui/panel.py', 'class Panel', 'class Board'))
        self.assertIn('missing from the game: gui.panel.Panel', self.check()[1])
        self.game('2', self.replaced('gui/panel.py', 'LIMIT = 5', ''))
        self.assertIn('missing from the game: gui.panel.LIMIT', self.check()[1])

    def test_a_removed_attribute_is_a_change(self):
        self.game('2', self.replaced('Events.py', 'onReady', 'onStarted'))
        self.assertEqual(self.check()[0], 'CHANGED')
        self.assertIn('no longer mentioned: Events: onReady', self.check()[1])

    def test_a_new_value_of_an_imported_constant_is_a_change(self):
        self.game('2', self.replaced('gui/panel.py', 'LIMIT = 5', 'LIMIT = 6'))
        self.assertEqual(self.check(), ('CHANGED', ['changed: gui.panel: <module level>']))

    def test_a_new_value_of_a_constant_imported_under_another_name_is_a_change(self):
        self.mod.write_text(MOD.replace('import LIMIT, Panel', 'import LIMIT as MOST, Panel'))
        self.accept()
        self.game('2', self.replaced('gui/panel.py', 'LIMIT = 5', 'LIMIT = 6'))
        self.assertEqual(self.check(), ('CHANGED', ['changed: gui.panel: <module level>']))

    def test_a_new_value_of_a_constant_read_through_its_module_is_a_change(self):
        self.mod.write_text(MOD.replace('from gui.panel import LIMIT, Panel', 'from gui import panel')
                            .replace('Panel()', 'panel.Panel(panel.LIMIT)').replace('Panel.draw', 'panel.Panel.draw'))
        self.game('1', {})
        self.accept()
        self.game('2', self.replaced('gui/panel.py', 'LIMIT = 5', 'LIMIT = 6'))
        self.assertEqual(self.check(), ('CHANGED', ['changed: gui.panel: <module level>']))

    def test_a_change_behind_a_re_export_is_seen(self):
        self.game('2', self.replaced('frameworks/model.py', 'def fill(self)', 'def fill(self, now)'))
        self.assertIn('changed: frameworks.model: Model.fill', self.check()[1])

    def test_a_change_in_a_base_class_is_seen(self):
        self.game('2', self.replaced('gui/base.py', '_setString', '_setText'))
        self.assertIn('no longer mentioned: gui.base: _setString', self.check()[1])

    def test_a_private_method_is_matched(self):
        self.mod.write_text(MOD.replace("import importlib\n", "import importlib\nimport plugins\n"))
        self.game('1', {})
        self.accept()
        self.game('2', self.replaced('plugins.py', 'return 1', 'return 2'))
        self.assertIn('changed: plugins: Marker.__stick', self.check()[1])

    def test_a_mod_that_stopped_using_a_removed_module_is_not_broken(self):
        self.mod.write_text(MOD.replace('from Events import g_events\n', ''))
        self.game('2', {}, gone=['Events.py'])
        self.assertEqual(self.check(), ('CHANGED', ['no longer reached: Events']))
        self.accept()
        self.assertEqual(self.check()[0], 'SAME')

    def test_without_a_baseline_nothing_is_proven(self):
        wot.BASELINE.unlink()
        self.assertEqual(self.check(), ('UNKNOWN', []))

    def test_diff_shows_the_change(self):
        self.game('2', self.replaced('gui/panel.py', 'return x', 'return -x'))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            wot.cmd_diff(mock.Mock(module='gui.panel', context=3))
        self.assertIn('+  UNARY_NEGATIVE', out.getvalue())
        with self.assertRaisesRegex(SystemExit, 'nowhere is not in'):
            wot.cmd_diff(mock.Mock(module='nowhere', context=3))

    def install(self, running=False, released=None):
        out = io.StringIO()
        with mock.patch.object(wot, 'game_running', return_value=running), \
                mock.patch.object(wot, 'released', side_effect=released or self.release), contextlib.redirect_stdout(out):
            wot.cmd_install(mock.Mock(mods=[], built=False))
        return out.getvalue()

    def release(self, slug, folder):
        (folder / wot.file_name(slug)).write_text('released')
        return folder / wot.file_name(slug)

    def mods_folders(self):
        folders = [self.root / 'game/mods/1.0.0.0', self.root / 'game/Aslain_custom_mods/mods/version']
        for folder in folders:
            folder.mkdir(parents=True)
            (folder / 'maksforge.mine_0.9.0.wotmod').write_text('old')
            (folder / 'other.mod_1.0.0.wotmod').write_text('theirs')
        return folders

    def test_install_replaces_only_the_mod_in_both_folders(self):
        folders = self.mods_folders()
        self.assertEqual(wot.installed_state('mine'), 'NOT INSTALLED')
        self.install()
        for folder in folders:
            self.assertEqual({path.name: path.read_text() for path in folder.iterdir()},
                             {'maksforge.mine_1.0.0.wotmod': 'released', 'other.mod_1.0.0.wotmod': 'theirs'})
        self.assertEqual(wot.installed_state('mine'), 'installed')
        (folders[1] / 'maksforge.mine_1.0.0.wotmod').unlink()
        self.assertEqual(wot.installed_state('mine'), 'NOT INSTALLED')

    def test_install_leaves_everything_alone_while_the_game_runs_or_without_a_release(self):
        folders = self.mods_folders()
        with self.assertRaisesRegex(SystemExit, 'running'):
            self.install(running=True)
        self.install(released=lambda slug, folder: None)
        for folder in folders:
            self.assertEqual((folder / 'maksforge.mine_0.9.0.wotmod').read_text(), 'old')

    def test_a_new_game_version_makes_the_mod_not_installed(self):
        self.mods_folders()
        self.install()
        self.game('2.0.0.0', {})
        self.assertEqual(wot.installed_state('mine'), 'NOT INSTALLED')

    def test_a_missing_release_is_skipped_with_its_reason(self):
        out = io.StringIO()
        failed = mock.Mock(returncode=1, stderr='release not found\n')
        with mock.patch.object(wot.subprocess, 'run', return_value=failed), contextlib.redirect_stdout(out):
            self.assertIsNone(wot.released('mine', self.root))
        self.assertIn('mine SKIPPED, no file from release mine-v1.0.0: release not found', out.getvalue())

    def test_status_reports_the_versions_the_bundles_are_pinned_to(self):
        out = io.StringIO()
        with mock.patch.object(wot, 'REPO', Path(wot.__file__).resolve().parents[3]), \
                mock.patch.object(wot, 'fetch', side_effect=OSError('offline')), contextlib.redirect_stdout(out):
            wot.cmd_status(None)
        self.assertRegex(out.getvalue(), r'OpenWG Gameface: pinned \d+\.\d+\.\d+, latest could not check')
        self.assertRegex(out.getvalue(), r'GUIFlash:        pinned \d+\.\d+\.\d+, latest could not check')

    def test_stage_carries_on_past_a_mod_without_a_page(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            wot.cmd_stage(mock.Mock(mods=[], notes=None))
        self.assertIn('mine NOT IN mods.json', out.getvalue())
        self.assertEqual(json.loads((wot.STAGE / 'plan.json').read_text()), [])

    def answering(self, code):
        (self.root / 'mods.json').write_text('{"mine": {"wgmods": 1}}')
        error = wot.urllib.error.HTTPError('', code, 'no', None, io.BytesIO())
        self.addCleanup(error.close)
        return mock.patch.multiple(wot, SKILL=self.root, fetch=mock.Mock(side_effect=error))

    def test_a_mod_still_in_its_first_review_is_named_and_skipped(self):
        out = io.StringIO()
        with self.answering(404), contextlib.redirect_stdout(out):
            wot.cmd_stage(mock.Mock(mods=[], notes=None))
        self.assertIn('mine skipped, WG Mods not public yet', out.getvalue())
        self.assertEqual(json.loads((wot.STAGE / 'plan.json').read_text()), [])

    def test_stage_stops_when_the_site_itself_fails(self):
        with self.answering(500), self.assertRaises(wot.urllib.error.HTTPError):
            wot.cmd_stage(mock.Mock(mods=[], notes=None))


if __name__ == '__main__':
    unittest.main()
