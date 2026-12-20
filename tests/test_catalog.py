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
        self.assertNotIn('sumatrapdf', ''.join(v.lower() for k, v in outputs.items() if k.startswith('macos/')))

    def test_store_source_and_scoop_detection_survive_generation(self):
        outputs = catalog.render()
        winget = outputs['windows/scripts/install-apps-winget.ps1']
        self.assertIn("Install-App '9PLM9XGG6VKS' -Source 'msstore'", winget)
        self.assertIn("Install-App 'Google.Chrome' -ScoopName 'googlechrome'", winget)
        self.assertNotIn('Google.CloudSDK', winget)
        self.assertIn("scoop install 'extras/gcloud'", outputs['windows/scripts/install-apps-scoop.ps1'])

    def test_full_native_providers_are_always_generated(self):
        outputs = self.render_modified(lambda data: data['programs'].reverse())
        node = outputs['windows/scripts/install-nodejs.ps1']
        self.assertIn("scoop install 'nodejs-lts'", node)
        self.assertIn('@anthropic-ai/claude-code', node)
        self.assertIn('brew "node@24"', outputs['macos/Brewfile'])
        self.assertIn('cask "visual-studio-code"', outputs['macos/Brewfile.apps'])

    def test_isolated_cli_sources_and_npm_selectors_are_validated(self):
        original = copy.deepcopy(self.data)
        cases = [('wa-cli', 'repository', '../other'), ('wa-cli', 'command', '../wa'),
                 ('wa-cli', 'private', 'yes'), ('pnpm', 'version', '9;other')]
        for ident, field, value in cases:
            with self.subTest(ident=ident, field=field):
                self.data = copy.deepcopy(original)
                entry = next(p for p in self.data['programs'] if p['id'] == ident)
                entry['platforms']['macos'][field] = value
                with self.assertRaises(ValueError):
                    catalog.validate(self.data, self.extensions)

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

    def test_only_three_windows_apps_remain_unmapped_on_mac(self):
        pending = {p['name'] for p in self.data['programs'] if p['platforms']['macos'].get('status') == 'unmapped'}
        self.assertEqual(pending, {'SumatraPDF', 'WinSCP', 'TreeSize Free'})

    def test_vendor_taps_render_before_qualified_packages(self):
        dev = catalog.render()['macos/Brewfile.dev']
        for tap, package in [('hashicorp/tap', 'terraform'), ('azure/functions', 'azure-functions-core-tools@4')]:
            self.assertEqual(dev.count(f'tap "{tap}"'), 1)
            self.assertIn(f'brew "{tap}/{package}"', dev)
            self.assertLess(dev.index(f'tap "{tap}"'), dev.index(f'brew "{tap}/{package}"'))
        self.assertIn('brew "postgresql@19"', dev)
        self.assertIn('cask "dotnet-sdk@8"', dev)
        self.assertIn('cask "dotnet-sdk@10"', dev)

    def test_vendor_package_requires_matching_explicit_tap(self):
        program = next(p for p in self.data['programs'] if p['name'] == 'Terraform')
        target = program['platforms']['macos']
        del target['tap']
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)
        target['tap'] = 'another/tap'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)
        target['tap'] = 'hashicorp/tap; unsafe'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_mremotenxt_uses_the_public_https_tap(self):
        apps = catalog.render()['macos/Brewfile.apps']
        self.assertIn('tap "tomeo/workstation", "https://github.com/tomeo/workstation.git"', apps)
        self.assertIn('cask "tomeo/workstation/mremotenxt"', apps)
        self.assertLess(apps.index('tap "tomeo/workstation"'), apps.index('cask "tomeo/workstation/mremotenxt"'))

    def test_external_package_trust_does_not_trust_entire_taps(self):
        outputs = catalog.render()
        for filename in ['macos/Brewfile.apps', 'macos/Brewfile.dev']:
            for line in outputs[filename].splitlines():
                if line.startswith('tap '):
                    self.assertNotIn('trusted:', line)
        self.assertIn('cask "tomeo/workstation/mremotenxt", trusted: true', outputs['macos/Brewfile.apps'])
        self.assertIn('brew "hashicorp/tap/terraform", trusted: true', outputs['macos/Brewfile.dev'])
        self.assertIn('brew "azure/functions/azure-functions-core-tools@4", trusted: true', outputs['macos/Brewfile.dev'])

    def test_public_tap_https_exception_still_requires_its_declared_tap(self):
        target = next(p for p in self.data['programs'] if p['name'] == 'mRemoteNG')['platforms']['macos']
        catalog.validate(self.data, self.extensions)
        target['tap_url'] = 'https://github.com/someone/other.git'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)
        target['tap_url'] = 'https://github.com/tomeo/workstation.git'
        del target['tap']
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_selected_macos_npm_tools_render_once_without_changing_windows(self):
        outputs = catalog.render()
        expected = ['@pnp/cli-microsoft365', 'elasticdump', 'md-mermaid-to-pdf', 'md-to-pdf', 'playwright']
        dev = outputs['macos/Brewfile.dev']
        windows = outputs['windows/scripts/install-nodejs.ps1']
        self.assertEqual(len([line for line in dev.splitlines() if line.startswith('npm ')]), 5)
        for package in expected:
            self.assertEqual(dev.count(f'npm "{package}"'), 1)
            self.assertIn(f"npm.cmd install --global '{package}'", windows)
        self.assertNotIn('npm "', outputs['macos/Brewfile'])

    def test_macos_npm_cannot_run_in_base_or_carry_brew_kind(self):
        program = next(p for p in self.data['programs'] if p['name'] == 'Microsoft 365 CLI')
        program['group'] = 'base'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)
        program['group'] = 'dev'
        program['platforms']['macos']['kind'] = 'formula'
        with self.assertRaises(ValueError):
            catalog.validate(self.data, self.extensions)

    def test_selected_store_apps_render_with_one_mas_prerequisite(self):
        outputs = catalog.render()
        apps = outputs['macos/Brewfile.apps']
        self.assertEqual(apps.count('brew "mas"'), 1)
        self.assertIn("mas 'PDFgear', id: 6469021132", apps)
        self.assertIn("mas 'Azure VPN Client', id: 1553936137", apps)
        self.assertNotIn('brew "mas"', outputs['macos/Brewfile'])
        self.assertNotIn('brew "mas"', outputs['macos/Brewfile.dev'])
        self.assertLess(apps.index('brew "mas"'), apps.index("mas '"))

    def test_store_ids_must_be_positive_numbers(self):
        program = next(p for p in self.data['programs'] if p['name'] == 'PDFgear')
        for invalid in ['0', '-1', '123.0', 'pdfgear', '00123']:
            with self.subTest(value=invalid):
                program['platforms']['macos']['package'] = invalid
                with self.assertRaises(ValueError):
                    catalog.validate(self.data, self.extensions)

    def test_store_display_name_is_literal_ruby(self):
        def change(data):
            program = next(p for p in data['programs'] if p['name'] == 'PDFgear')
            program['name'] = "An app's #{name}"
        apps = self.render_modified(change)['macos/Brewfile.apps']
        self.assertIn("mas 'An app\\'s #{name}', id: 6469021132", apps)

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
