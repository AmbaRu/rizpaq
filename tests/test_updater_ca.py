from __future__ import annotations

import ssl
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import updater  # noqa: E402


class CAContextTests(unittest.TestCase):
    def test_ca_bundle_found_in_source_tree(self):
        path = updater._ca_bundle_path()
        self.assertIsNotNone(path)
        self.assertEqual(path.name, "cacert.pem")
        self.assertTrue(path.is_file())

    def test_ca_bundle_found_in_frozen_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ca = base / "_internal" / "certifi" / "cacert.pem"
            ca.parent.mkdir(parents=True)
            ca.write_bytes(b"test-ca")
            with mock.patch.object(updater.sys, "frozen", True, create=True), \
                    mock.patch.object(updater.sys, "executable", str(base / "Rizpaq.exe")):
                self.assertEqual(updater._ca_bundle_path(), ca)

    def test_ssl_context_loads_bundled_roots(self):
        loaded = []
        fake = mock.Mock()
        fake.load_verify_locations.side_effect = lambda **kw: loaded.append(kw)
        with mock.patch.object(updater.ssl, "create_default_context",
                               return_value=fake):
            context = updater._ssl_context()
        self.assertIs(context, fake)
        self.assertEqual(len(loaded), 1)
        self.assertTrue(str(loaded[0].get("cafile", "")).endswith("cacert.pem"))

    def test_default_urlopen_passes_ssl_context(self):
        with mock.patch.object(updater.urllib.request, "urlopen") as fake:
            updater._urlopen("request", timeout=7)
        args, kwargs = fake.call_args
        self.assertEqual(args[0], "request")
        self.assertEqual(kwargs["timeout"], 7)
        self.assertIsInstance(kwargs["context"], ssl.SSLContext)

    def test_fetch_uses_default_opener_with_context(self):
        with mock.patch.object(updater, "_urlopen",
                               side_effect=RuntimeError("custom opener used")):
            with self.assertRaises(updater.UpdateError) as caught:
                updater.fetch_manifest("https://example.com/latest.json")
        self.assertIn("custom opener used", str(caught.exception))

    def test_download_uses_default_opener_with_context(self):
        info = {
            "url": "https://example.com/Rizpaq-9.9.9-win64.zip",
            "sha256": "",
        }
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(updater, "_urlopen",
                                   side_effect=RuntimeError("custom opener used")):
                with self.assertRaises(updater.UpdateError) as caught:
                    updater.download_update(info, tmp)
        self.assertIn("custom opener used", str(caught.exception))

    def test_certificate_error_has_hint(self):
        err = urllib.error.URLError(
            "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: "
            "unable to get local issuer certificate (_ssl.c:1081)"
        )
        with mock.patch.object(updater, "_urlopen", side_effect=err):
            with self.assertRaises(updater.UpdateError) as caught:
                updater.fetch_manifest("https://example.com/latest.json")
        self.assertIn("SSL_CERT_FILE", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
