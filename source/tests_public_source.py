"""Inspect the distributable source allowlist without printing file contents."""
from pathlib import Path
import importlib.util
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PublicSourceTests(unittest.TestCase):
    def test_reviewed_export(self):
        spec = importlib.util.spec_from_file_location('export_policy', ROOT/'release.py')
        packaging = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(packaging)
        names = set()
        sensitive = re.compile(rb'(?:gh[pousr]_[a-zA-Z0-9]{36,}|github_pat_[a-zA-Z0-9_]{70,}|'
                               rb'sk-(?:proj-)?[a-zA-Z0-9_-]{32,}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|'
                               rb'[A-Za-z]:[\\/]Users[\\/][^\\/\s]+[\\/])')
        for path, relative in packaging.source_payload(ROOT):
            name = relative.as_posix()
            self.assertNotIn(name.casefold(), names, name)
            names.add(name.casefold())
            self.assertNotIn(relative.name, ('AGENTS.md', 'NEXT_UPDATE.md', '.env', 'engineering_terms.json'))
            self.assertNotIn('.agent-', name)
            self.assertNotIn(path.suffix.lower(), ('.pdf', '.pem', '.pfx', '.key', '.safetensors'))
            if not name.startswith('licenses/third-party/'):
                self.assertFalse(sensitive.search(path.read_bytes()), name)
            if name.startswith('assets/') and path.suffix in {'.js', '.svg', '.css'}:
                data = path.read_bytes()
                self.assertFalse(re.search(rb'(?i)\.build[/\\]+qa[/\\]+|\bPD-\d{2,}-[a-z]', data), name)
                self.assertFalse(re.search(rb'(?i)[a-z]:[/\\]+(?:projects|workspaces?)[/\\]+', data), name)
        for path in (ROOT/'source').glob('*.py'):
            self.assertIn(path.relative_to(ROOT).as_posix().casefold(), names)
        for item in ('privacy.md', 'security.md', 'docs/sbom.cdx.json', 'for_ai_agent.md'):
            self.assertIn(item, names)
