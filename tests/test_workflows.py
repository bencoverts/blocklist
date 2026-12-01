import json
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
MAX_SIZE = 50 * 1024 * 1024


def workflow_script(filename, step_name):
    """Read a literal run block so tests execute the production Bash, not a copy."""
    lines = (ROOT / '.github' / 'workflows' / filename).read_text().splitlines()
    start = lines.index(f'      - name: {step_name}') + 1
    run = lines.index('        run: |', start) + 1
    end = run
    while end < len(lines) and (not lines[end].strip() or lines[end].startswith('          ')):
        end += 1
    return textwrap.dedent('\n'.join(lines[run:end])) + '\n'


FAKE_COMMAND = '''#!/usr/bin/python3
import json
import os
from pathlib import Path
import shutil
import sys

command = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['COMMAND_LOG'], 'a') as log:
    log.write(json.dumps([command, *args]) + '\\n')
if command == 'curl':
    source = args[-1]
    if source == os.environ.get('FAILED_SOURCE'):
        sys.exit(28)
    shutil.copyfile(Path(os.environ['FIXTURES']) / source, args[args.index('-o') + 1])
elif command == 'gh':
    if args[:2] == ['release', 'view']:
        sys.exit(int(os.environ.get('RELEASE_MISSING', '0')))
    if args[:2] == ['release', os.environ.get('FAILED_RELEASE_COMMAND')]:
        sys.exit(1)
'''


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.bin = self.work / 'bin'
        self.bin.mkdir()
        self.fixtures = self.work / 'fixtures'
        self.fixtures.mkdir()
        self.log = self.work / 'commands.jsonl'
        for command in ('curl', 'git', 'gh'):
            executable = self.bin / command
            executable.write_text(FAKE_COMMAND)
            executable.chmod(0o755)
        self.env = {
            'PATH': f'{self.bin}:/usr/bin:/bin',
            'HOME': str(self.work),
            'LC_ALL': 'C',
            'COMMAND_LOG': str(self.log),
            'FIXTURES': str(self.fixtures),
            'DOMAIN_URL': 'domains',
            'IP_URL': 'ips',
            'SITUS_JUDI': 'gambling',
        }
        for name, content in {
            'domains': b'one.example\n\ntwo.example\n',
            'ips': b'192.0.2.1\n',
            'gambling': b'blocked.example\n',
        }.items():
            (self.fixtures / name).write_bytes(content)
        self.readme = (
            '# Keep this introduction\n\n<!-- SUMMARY:START -->\n'
            'Old summary\n<!-- SUMMARY:END -->\n\nKeep this footer\n'
        )
        (self.work / 'README.md').write_text(self.readme)

    def run_step(self, filename, name):
        return subprocess.run(
            ['bash', '--noprofile', '--norc', '-e', '-o', 'pipefail', '-c',
             workflow_script(filename, name)],
            cwd=self.work, env=self.env, text=True, capture_output=True, timeout=60,
        )

    def commands(self, command):
        if not self.log.exists():
            return []
        return [entry[1:] for line in self.log.read_text().splitlines()
                if (entry := json.loads(line))[0] == command]

    def update(self):
        return self.run_step('update.yml', 'Download and Update Blocklist')

    def release(self):
        return self.run_step('upload_release.yml', 'Delete existing release & create new one')

    def test_update_preserves_small_downloads_and_replaces_only_summary(self):
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        for source, target in [('domains', 'domains.txt'), ('ips', 'ipaddress_isp.txt'),
                               ('gambling', 'situs_judi.txt')]:
            self.assertEqual((self.work / target).read_bytes(),
                             (self.fixtures / source).read_bytes())
        summary = (self.work / 'README.md').read_text()
        self.assertTrue(summary.startswith('# Keep this introduction\n\n<!-- SUMMARY:START -->\n'))
        self.assertTrue(summary.endswith('<!-- SUMMARY:END -->\n\nKeep this footer\n'))
        self.assertEqual(summary.count('<!-- SUMMARY:START -->'), 1)
        self.assertEqual(summary.count('<!-- SUMMARY:END -->'), 1)
        self.assertNotIn('Old summary', summary)
        for row in ('| Domains      | 2 |', '| IP Address   | 1 |', '| Situs Judi   | 1 |'):
            self.assertIn(row, summary)
        commits = [args for args in self.commands('git') if args[:2] == ['commit', '-m']]
        self.assertEqual(len(commits), 1)
        self.assertTrue(commits[0][2].startswith('Updated on '))
        self.assertEqual(self.commands('git')[-1], ['push', '-u', 'origin', 'main'])

    def test_each_download_failure_aborts_before_summary_or_git_changes(self):
        for source, position in [('domains', 1), ('ips', 2), ('gambling', 3)]:
            with self.subTest(source=source):
                self.log.unlink(missing_ok=True)
                self.env['FAILED_SOURCE'] = source
                result = self.update()
                self.assertEqual(result.returncode, 28, result.stderr)
                self.assertEqual(len(self.commands('curl')), position)
                self.assertEqual(self.commands('git'), [])
                self.assertEqual((self.work / 'README.md').read_text(), self.readme)

    def test_file_at_size_limit_is_not_split(self):
        source = self.fixtures / 'domains'
        # A sparse fixture exercises the real 50 MiB boundary without a large checkout.
        with source.open('wb') as handle:
            handle.truncate(MAX_SIZE)
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.work / 'domains.txt').stat().st_size, MAX_SIZE)
        self.assertEqual(list(self.work.glob('domains_*.txt')), [])

    def test_oversized_lists_split_in_order_without_losing_bytes(self):
        payload = b'example.test\n' * (MAX_SIZE // len(b'example.test\n') + 1)
        for name in ('domains', 'ips', 'gambling'):
            (self.fixtures / name).write_bytes(payload)
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        for base in ('domains', 'ipaddress_isp', 'situs_judi'):
            with self.subTest(base=base):
                self.assertFalse((self.work / f'{base}.txt').exists())
                parts = sorted(self.work.glob(f'{base}_*.txt'))
                self.assertEqual([part.name for part in parts],
                                 [f'{base}_001.txt', f'{base}_002.txt'])
                self.assertEqual(parts[0].stat().st_size, MAX_SIZE)
                self.assertEqual(b''.join(part.read_bytes() for part in parts), payload)
                self.assertEqual(list(self.work.glob(f'{base}_???')), [])

    def prepare_release_files(self):
        for filename, contents in [('domains.txt', 'one.example\ntwo.example\n'),
                                   ('ipaddress_isp.txt', '192.0.2.1\n'),
                                   ('situs_judi.txt', 'blocked.example\n')]:
            (self.work / filename).write_text(contents)

    def assert_release_assets(self):
        create = self.commands('gh')[-1]
        self.assertEqual(create[:3], ['release', 'create', 'latest'])
        self.assertEqual(create[-3:], ['domains.txt', 'ipaddress_isp.txt', 'situs_judi.txt'])
        notes = create[create.index('--notes') + 1]
        for text in ('domains.txt: 2 domains', 'ipaddress_isp.txt: 1 IP addresses',
                     'situs_judi.txt: 1 domains'):
            self.assertIn(text, notes)

    def test_existing_release_is_replaced_with_all_assets_and_counts(self):
        self.prepare_release_files()
        result = self.release()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.commands('gh')[:2],
                         [['release', 'view', 'latest'], ['release', 'delete', 'latest', '-y']])
        self.assertEqual(len(self.commands('gh')), 3)
        self.assert_release_assets()

    def test_missing_release_is_created_without_deleting(self):
        self.prepare_release_files()
        self.env['RELEASE_MISSING'] = '1'
        result = self.release()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.commands('gh')), 2)
        self.assertEqual(self.commands('gh')[0], ['release', 'view', 'latest'])
        self.assert_release_assets()

    def test_failed_release_deletion_prevents_creation(self):
        self.prepare_release_files()
        self.env['FAILED_RELEASE_COMMAND'] = 'delete'
        result = self.release()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.commands('gh'),
                         [['release', 'view', 'latest'], ['release', 'delete', 'latest', '-y']])

    def test_release_creation_failure_is_not_reported_as_success(self):
        self.prepare_release_files()
        self.env['FAILED_RELEASE_COMMAND'] = 'create'
        result = self.release()
        self.assertNotEqual(result.returncode, 0)
        self.assert_release_assets()


if __name__ == '__main__':
    unittest.main()
