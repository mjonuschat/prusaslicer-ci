"""Check cross-build handoffs against the release artifact contract."""
import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]


def jobs(name):
    return yaml.safe_load((ROOT / '.github/workflows' / name).read_text())['jobs']


class CrossContractTests(unittest.TestCase):
    def test_windows_packages_all_required_runtime_and_fallback_files(self):
        package = jobs('cross_windows.yml')['package']
        steps = str(package['steps'])
        for name in ('vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll',
                     'msvcp140_codecvt_ids.dll', 'mesa/opengl32.dll',
                     'PrusaSlicer-Installer-', '+win64-', 'installer.iss'):
            with self.subTest(name=name):
                self.assertIn(name, steps)
        self.assertEqual(package['needs'], 'compile')
        stage = next(step['run'] for step in package['steps'] if step.get('name') == 'Stage app')
        self.assertIn('PrusaSlicer.exe', stage)
        self.assertIn('Test-Path', stage)
        runtime = next(step['run'] for step in package['steps'] if step.get('name') == 'Resolve VC++ runtime')
        self.assertIn('vswhere.exe', runtime)
        self.assertNotIn('Visual Studio\\2022\\Enterprise', runtime)
        installer = (ROOT / '.github/scripts/installer.iss').read_text()
        self.assertIn('OutputBaseFilename=PrusaSlicer-Installer-{#Version}', installer)

    def test_macos_preserves_app_before_signing_and_release_guard(self):
        package = jobs('cross_macos.yml')['package']
        steps = package['steps']
        names = [step.get('name', '') for step in steps]
        self.assertLess(names.index('Unpack app'), names.index('Sign and notarize release'))
        unpack = next(step['run'] for step in steps if step.get('name') == 'Unpack app')
        self.assertIn('tar -xzf', unpack)
        self.assertIn('CFBundleExecutable', unpack)
        signing = next(step for step in steps if step.get('name') == 'Sign and notarize release')
        self.assertIn("refs/heads/build/", signing['if'])
        self.assertIn('xcrun stapler validate', signing['run'])
        self.assertEqual(package['environment'], 'self-hosted-approval')

    def test_cross_compile_gates_pull_requests_and_hashes_toolchains(self):
        for workflow in ('cross_macos.yml', 'cross_windows.yml'):
            with self.subTest(workflow=workflow):
                compile_job = jobs(workflow)['compile']
                sdk = next(step['run'] for step in compile_job['steps'] if step.get('name') == 'Identify SDK')
                self.assertIn('id=$(sha256sum ', sdk)
                self.assertIn('"id=${id:0:16}"', sdk)
                self.assertIn('self-hosted-approval', compile_job['environment'])
                cache = next(step for step in compile_job['steps']
                             if step.get('uses', '').startswith('actions/cache/restore@'))
                key = cache['with']['key']
                for component in ('steps.sdk.outputs.id', 'env.IMAGE', 'env.TOOLCHAIN', 'deps/**'):
                    self.assertIn(component, key)


if __name__ == '__main__':
    unittest.main()
