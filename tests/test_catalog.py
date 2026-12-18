import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('program_catalog', ROOT / 'tools/render_catalog.py')
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.data, self.extensions = catalog.load()

    def render_modified(self, change):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT / 'catalog', root / 'catalog')
            shutil.copytree(ROOT / 'windows/templates', root / 'windows/templates')
            change(self.data)
            (root / 'catalog/programs.json').write_text(json.dumps(self.data), encoding='utf-8')
            return catalog.render(root)

    def test_one_program_change_updates_both_platforms_and_overview(self):
        def change(data):
            chrome = next(p for p in data['programs'] if p['id'] == 'google-chrome')
            chrome['platforms']['macos']['package'] = 'example-mac-browser'
            chrome['platforms']['windows']['package'] = 'Example.WindowsBrowser'
        outputs = self.render_modified(change)
        self.assertIn('cask "example-mac-browser"', outputs['macos/Brewfile.apps'])
        self.assertIn("Install-App 'Example.WindowsBrowser'", outputs['windows/scripts/install-apps-winget.ps1'])
        self.assertIn('example-mac-browser', outputs['docs/programs.md'])
        self.assertIn('Example.WindowsBrowser', outputs['docs/programs.md'])

    def test_unmapped_platform_is_visible_but_not_installed(self):
        outputs = self.render_modified(lambda data: None)
        for program in self.data['programs']:
            target = program['platforms']['macos']
            if target.get('status') == 'unmapped':
                self.assertIn(program['name'], outputs['docs/programs.md'])
                self.assertIn(target['reason'], outputs['docs/programs.md'])
        self.assertNotIn('Herdr', ''.join(v for k, v in outputs.items() if k.startswith('macos/')))

    def test_store_source_and_scoop_detection_survive_generation(self):
        outputs = catalog.render()
        winget = outputs['windows/scripts/install-apps-winget.ps1']
        self.assertIn("Install-App '9PLM9XGG6VKS' -Source 'msstore'", winget)
        self.assertIn("Install-App 'Google.Chrome' -ScoopName 'googlechrome'", winget)
        self.assertNotIn('Google.CloudSDK', winget)
        self.assertIn("scoop install 'extras/gcloud'", outputs['windows/scripts/install-apps-scoop.ps1'])

    def test_node_is_installed_before_npm_even_if_catalog_is_reordered(self):
        outputs = self.render_modified(lambda data: data['programs'].reverse())
        node = outputs['windows/scripts/install-nodejs.ps1']
        self.assertLess(node.index("scoop install 'nodejs-lts'"), node.index('npm i -g'))

    def test_duplicate_identity_or_package_is_rejected(self):
        self.data['programs'].append(copy.deepcopy(self.data['programs'][0]))
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)
        self.data['programs'][-1]['id'] = 'different-id'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_missing_platform_decision_and_typos_are_rejected(self):
        original = copy.deepcopy(self.data)
        del self.data['programs'][0]['platforms']['macos']
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)
        self.data = original
        self.data['programs'][0]['platforms']['windows']['souce'] = 'msstore'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_command_injection_in_package_token_is_rejected(self):
        self.data['programs'][0]['platforms']['windows']['package'] = "git; Write-Host unsafe"
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_unknown_manager_and_invalid_stage_are_rejected(self):
        target = self.data['programs'][0]['platforms']['windows']
        target['manager'] = 'unknown-manager'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)
        target['manager'] = 'npm'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_duplicate_extension_is_rejected(self):
        self.extensions['extensions'].append(self.extensions['extensions'][0])
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_check_reports_stale_output_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ['catalog', 'tools', 'windows/templates']:
                shutil.copytree(ROOT / name, root / name)
            command = [sys.executable, str(root / 'tools/render_catalog.py')]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            target = root / 'macos/Brewfile'
            target.write_text('# Out of date\n', encoding='utf-8')
            before = {str(p): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            result = subprocess.run(command + ['--check'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn('STALE macos/Brewfile', result.stdout)
            self.assertEqual(before, {str(p): p.read_bytes() for p in root.rglob('*') if p.is_file()})


if __name__ == '__main__':
    unittest.main()
