#!/usr/bin/env python3
"""Render platform package lists from the shared program catalog."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ('base', 'apps', 'dev')
STAGES = {
    'bootstrap': 'install-scoop', 'scoop': 'install-apps-scoop',
    'winget': 'install-apps-winget', 'node': 'install-nodejs',
    'vscode': 'install-vscode', 'fonts': 'install-fonts',
}
TOKEN = re.compile(r'^[A-Za-z0-9@][A-Za-z0-9@+._/:-]*$')
BANNER = '# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.\n'
PUBLIC_TAPS = {
    'tomeo/workstation': 'https://github.com/tomeo/workstation.git',
    'hashicorp/tap': 'https://github.com/hashicorp/homebrew-tap.git',
    'azure/functions': 'https://github.com/Azure/homebrew-functions.git',
}



def load(root=ROOT):
    catalog = json.loads((root / 'catalog/programs.json').read_text(encoding='utf-8'))
    extensions = json.loads((root / 'catalog/vscode-extensions.json').read_text(encoding='utf-8'))
    validate(catalog, extensions)
    return catalog, extensions


def validate(catalog, extensions):
    if catalog.get('version') != 1 or extensions.get('version') != 1:
        raise ValueError('Unsupported catalog version')
    seen = set()
    packages = set()
    tap_sources = {}
    for program in catalog['programs']:
        if set(program) - {'id', 'name', 'group', 'platforms', 'notes'}:
            raise ValueError('Unknown program field')
        ident = program['id']
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', ident) or ident in seen:
            raise ValueError(f'Invalid or duplicate program ID: {ident}')
        seen.add(ident)
        if program['group'] not in GROUPS or not program['name'].strip():
            raise ValueError(f'Invalid name/group: {ident}')
        if set(program['platforms']) != {'windows', 'macos'}:
            raise ValueError(f'Both platform decisions are required: {ident}')
        for platform, target in program['platforms'].items():
            if target.get('status') == 'unmapped':
                if not target.get('reason') or set(target) != {'status', 'reason'}:
                    raise ValueError(f'Unmapped platform needs a reason and no package: {ident}')
                continue
            if 'status' in target:
                raise ValueError(f'Unknown platform status: {ident}')
            manager, package = target['manager'], target['package']
            allowed = ({'manager', 'package', 'kind', 'tap', 'tap_url', 'trusted'} if platform == 'macos'
                       else {'manager', 'package', 'stage', 'source', 'detect_scoop'}) | {'command', 'version', 'repository', 'private'}
            if set(target) - allowed:
                raise ValueError(f'Unknown platform field: {ident}')
            if not TOKEN.fullmatch(package):
                raise ValueError(f'Invalid package token: {ident}')
            key = (platform, manager, package)
            if key in packages:
                raise ValueError(f'Duplicate platform package: {key}')
            packages.add(key)
            if manager == 'python':
                if (set(target) != {'manager', 'package', 'command', 'repository', 'private'} or
                        not re.fullmatch(r'[a-z0-9-]+', package) or
                        not re.fullmatch(r'[a-z][a-z0-9-]*', target['command']) or
                        not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*', target['repository']) or
                        type(target['private']) is not bool or program['group'] != 'dev'):
                    raise ValueError(f'Invalid isolated Python CLI: {ident}')
                continue
            if 'repository' in target or 'private' in target:
                raise ValueError(f'Only Python CLI entries declare GitHub sources: {ident}')
            if 'version' in target or 'command' in target:
                if (manager != 'npm' or not re.fullmatch(r'latest|[1-9][0-9]*', target.get('version', '')) or
                        not re.fullmatch(r'[a-z][a-z0-9-]*', target.get('command', '')) or program['group'] != 'dev'):
                    raise ValueError(f'Invalid managed npm CLI: {ident}')
            if platform == 'macos':
                if manager not in {'brew', 'npm', 'mas', 'system'}:
                    raise ValueError(f'Unsupported macOS manager: {manager}')
                if manager == 'brew' and target.get('kind') not in {'formula', 'cask'}:
                    raise ValueError(f'Homebrew package needs formula/cask kind: {ident}')
                if manager != 'brew' and 'kind' in target:
                    raise ValueError(f'Only Homebrew packages have a formula/cask kind: {ident}')
                tap = target.get('tap')
                if 'trusted' in target and (manager != 'brew' or tap is None or target['trusted'] is not True):
                    raise ValueError(f'Trust must explicitly select one qualified Homebrew package: {ident}')
                tap_url = target.get('tap_url')
                public_tap = tap is not None and tap_url == PUBLIC_TAPS.get(tap)
                if tap_url is not None and not public_tap and (tap is None or not re.fullmatch(r'git@github\.com:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git', tap_url)):
                    raise ValueError(f'Tap URLs must use SSH, or the reviewed public HTTPS source: {ident}')
                if tap is not None:
                    if manager != 'brew' or not re.fullmatch(r'[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9-]*', tap):
                        raise ValueError(f'Invalid Homebrew tap: {ident}')
                    if not package.startswith(tap + '/') or package.count('/') != 2:
                        raise ValueError(f'Package must belong to its declared tap: {ident}')
                    if tap in tap_sources and tap_sources[tap] != tap_url:
                        raise ValueError(f'Conflicting URLs for Homebrew tap: {tap}')
                    tap_sources[tap] = tap_url
                elif manager == 'brew' and '/' in package:
                    raise ValueError(f'Qualified Homebrew packages need an explicit tap: {ident}')
                if manager == 'npm' and program['group'] == 'base':
                    raise ValueError(f'macOS npm tools must run after base Node installation: {ident}')
                if manager == 'mas' and not re.fullmatch(r'[1-9][0-9]*', package):
                    raise ValueError(f'Mac App Store packages need a positive numeric app ID: {ident}')
            else:
                stage = target.get('stage')
                if stage not in STAGES or manager not in {'scoop', 'winget', 'npm'}:
                    raise ValueError(f'Unsupported Windows manager/stage: {ident}')
                if (manager == 'winget') != (stage == 'winget') or (manager == 'npm' and stage != 'node'):
                    raise ValueError(f'Incompatible Windows manager/stage: {ident}')
                for field in ('source', 'detect_scoop'):
                    if field in target and not TOKEN.fullmatch(target[field]):
                        raise ValueError(f'Invalid {field}: {ident}')
    if extensions.get('platforms') != ['windows', 'macos']:
        raise ValueError('VS Code extensions must cover Windows and macOS')
    if len(set(extensions['extensions'])) != len(extensions['extensions']):
        raise ValueError('Duplicate VS Code extension')
    for extension in extensions['extensions']:
        if not TOKEN.fullmatch(extension):
            raise ValueError(f'Invalid extension ID: {extension}')


def ps(value):
    return "'" + value.replace("'", "''") + "'"


def ruby_string(value):
    # Single-quoted Ruby strings keep display names literal, including #{...}.
    return "'" + value.replace('\\', '\\\\').replace("'", "\\'") + "'"


def windows_command(target):
    package = ps(target['package'])
    manager = target['manager']
    if manager == 'scoop':
        return f'scoop install {package}'
    if manager == 'npm':
        if target.get('version'):
            return f"# {target['package']}@{target['version']} is installed by shared/cli_tools.py."
        return f"npm.cmd install --global {package}\nif ($LASTEXITCODE -ne 0) {{ throw 'npm package installation failed' }}"
    command = f'Install-App {package}'
    if target.get('detect_scoop'):
        command += ' -ScoopName ' + ps(target['detect_scoop'])
    if target.get('source'):
        command += ' -Source ' + ps(target['source'])
    return command


def display(target):
    if target.get('status') == 'unmapped':
        return 'Pending: ' + target['reason']
    if target['manager'] == 'system':
        return 'Provided by the operating system'
    source = target['manager']
    if source == 'python':
        return f"Python CLI: `{target['command']}` from `{target['repository']}`"
    if target.get('kind') == 'cask':
        source += ' cask'
    if target.get('source'):
        source += '/' + target['source']
    package = target['package'] + ('@' + target['version'] if target.get('version') else '')
    return f"{source}: `{package}`"


def render(root=ROOT):
    catalog, extensions = load(root)
    programs = catalog['programs']
    outputs = {}
    for group in GROUPS:
        lines = [BANNER.rstrip()]
        taps = {p['platforms']['macos']['tap']: p['platforms']['macos'].get('tap_url') for p in programs
                if p['group'] == group and p['platforms']['macos'].get('tap')}
        for tap, url in sorted(taps.items()):
            lines.append(f'tap "{tap}"' + (f', "{url}"' if url else ''))
        if any(p['group'] == group and p['platforms']['macos'].get('manager') == 'mas' for p in programs):
            # Provider prerequisite, selected only with a group containing store apps.
            lines.append('brew "mas"')
        for program in programs:
            target = program['platforms']['macos']
            if program['group'] != group:
                continue
            if target.get('manager') == 'brew':
                kind = 'brew' if target['kind'] == 'formula' else 'cask'
                lines.append(f'{kind} "{target["package"]}"' + (', trusted: true' if target.get('trusted') else ''))
            elif target.get('manager') == 'npm' and not target.get('version'):
                lines.append(f'npm "{target["package"]}"')
            elif target.get('manager') == 'mas':
                lines.append(f'mas {ruby_string(program["name"])}, id: {target["package"]}')
        filename = 'Brewfile' if group == 'base' else f'Brewfile.{group}'
        outputs[f'macos/{filename}'] = '\n'.join(lines) + '\n'
    for stage, filename in STAGES.items():
        commands = []
        stage_programs = sorted(programs, key=lambda p: p['platforms']['windows'].get('manager') == 'npm')
        for program in stage_programs:
            target = program['platforms']['windows']
            if target.get('stage') != stage:
                continue
            command = windows_command(target)
            if stage == 'fonts':
                package = target['package']
                command = f'''if (Test-Path "$env:ProgramData/scoop/apps/{package}") {{
    Write-Host '{package} is already installed globally, skipping'
}} else {{
    {command}
}}'''
            commands.append(command)
        if stage == 'vscode':
            node = next(p for p in programs if p['id'] == 'nodejs')
            commands.append(windows_command(node['platforms']['windows']))
        template = (root / f'windows/templates/{filename}.ps1.in').read_text(encoding='utf-8')
        content = template.replace('{{packages}}', '\n'.join(commands))
        if '{{' in content:
            raise ValueError(f'Unresolved template placeholder: {filename}')
        outputs[f'windows/scripts/{filename}.ps1'] = BANNER + content
    lines = ['# Programs', '',
             'Generated from `catalog/programs.json`; edit that source and run',
             '`python tools/render_catalog.py`. Pending means no installation is enabled',
             'on that platform; it does not mean the program is unavailable.', '',
             'Package lists are installed directly by workstation.', '']
    for group in GROUPS:
        lines += [f'## {group.title()}', '', '| Program | macOS | Windows |', '| --- | --- | --- |']
        for program in programs:
            if program['group'] != group:
                continue
            targets = program['platforms']
            cells = [program['name'], display(targets['macos']), display(targets['windows'])]
            lines.append('| ' + ' | '.join(cell.replace('|', '\\|').replace('\n', ' ') for cell in cells) + ' |')
        lines.append('')
    notes = [f"- **{p['name']}:** {p['notes']}" for p in programs if p.get('notes')]
    if notes:
        lines += ['## Notes', '', *notes, '']
    lines += ['## VS Code extensions', '',
              f"{len(extensions['extensions'])} extension IDs are maintained in",
              '`catalog/vscode-extensions.json`. Both platform installers consume',
              'this list through `tools/vscode/setup.cjs`; see [VS Code setup](vscode.md).', '']
    outputs['docs/programs.md'] = '\n'.join(lines)
    return outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if generated files are stale; write nothing')
    args = parser.parse_args(argv)
    try:
        outputs = render()
        stale = []
        for name, content in outputs.items():
            path = ROOT / name
            existing = path.read_text(encoding='utf-8') if path.exists() else None
            if existing == content:
                continue
            stale.append(name)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf-8', newline='\n')
            print(('STALE ' if args.check else 'WROTE ') + name)
        return 1 if args.check and stale else 0
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.exit(2, f'Invalid program catalog: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
