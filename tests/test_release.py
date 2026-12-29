import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app_info import APP_VERSION
from core.update_signing import verify_signed_data
from core.updates import PACKAGE_KINDS, UpdateClient, manifest_name, package_name
from public_key import PUBLIC_KEY_PEM
from scripts.package_release import RELEASE_TARGETS, sign_packages


class ReleaseTests(unittest.TestCase):
    def test_complete_release_signs_every_target_and_is_readable_by_updater(self):
        # Use a disposable key; the published trust key must never be needed by tests.
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                               serialization.PublicFormat.SubjectPublicKeyInfo)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            private = root / "key.pem"
            private.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                                  serialization.PrivateFormat.PKCS8,
                                                  serialization.NoEncryption()))
            for target, arch in RELEASE_TARGETS:
                for kind in PACKAGE_KINDS[target]:
                    (root / package_name(APP_VERSION, arch, kind, target)).write_bytes(b"test artifact")
            with patch("scripts.package_release.PUBLIC_KEY_PEM", public.decode()):
                sign_packages(root, private, RELEASE_TARGETS)
            for target, arch in RELEASE_TARGETS:
                manifest = root / manifest_name(arch, target)
                verify_signed_data(manifest.read_bytes(), manifest.with_suffix(".json.sig").read_bytes(), public)
                packages = json.loads(manifest.read_bytes())["packages"]
                assets = {entry["name"]: i for i, entry in enumerate(packages.values())}
                release = UpdateClient(public_key=public)._read_manifest(
                    manifest.read_bytes(), APP_VERSION, arch, assets, target)
                self.assertEqual(set(release.packages), set(PACKAGE_KINDS[target]))

    def test_partial_release_is_not_signed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = root / "key.pem"
            key.touch()
            with self.assertRaises(FileNotFoundError):
                sign_packages(root, key, RELEASE_TARGETS)
            self.assertEqual(list(root.glob("*.sig")), [])
