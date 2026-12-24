"""Require an explicit, approved rehearsal ref before using signing secrets."""
import pathlib
import unittest
import yaml


class SigningGateTests(unittest.TestCase):
    def test_rehearsal_signing_is_opt_in_and_restricted(self):
        path = pathlib.Path(__file__).resolve().parents[1] / '.github/workflows/cross_macos.yml'
        workflow = yaml.safe_load(path.read_text())
        call = workflow[True]['workflow_call']
        self.assertFalse(call['inputs']['sign_rehearsal']['default'])
        package = workflow['jobs']['package']
        self.assertEqual(package['environment'], 'self-hosted-approval')
        for name in ('Install rcodesign', 'Sign and notarize release'):
            condition = next(s['if'] for s in package['steps'] if s.get('name') == name)
            self.assertIn('inputs.sign_rehearsal', condition)
            self.assertIn("github.ref == 'refs/heads/cross-release-rehearsal'", condition)
        development = next(s for s in package['steps'] if s.get('name') == 'Package development build')
        self.assertIn('inputs.sign_rehearsal', development['if'])


if __name__ == '__main__':
    unittest.main()
