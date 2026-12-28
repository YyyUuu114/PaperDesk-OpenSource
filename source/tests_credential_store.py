"""Credential API tests use dummy data and do not write the user's vault."""
import ctypes
import unittest
from unittest.mock import patch

import credential_store as store


class FakeCredentials:
    def __init__(self, secret=b"dummy-test-key", read_success=True, write_success=True):
        self.secret = secret
        self.read_success = read_success
        self.write_success = write_success
        self.freed = False
        self.deleted = None

    def CredWriteW(self, pointer, flags):
        self.written = pointer
        credential = pointer.contents
        self.written_secret = ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize)
        return self.write_success

    def CredReadW(self, target, kind, flags, result):
        if not self.read_success:
            return False
        self.buffer = (store.wintypes.BYTE * len(self.secret)).from_buffer_copy(self.secret)
        self.credential = store._CREDENTIALW()
        self.credential.Type = kind
        self.credential.TargetName = target
        self.credential.UserName = store._USERNAME
        self.credential.CredentialBlob = ctypes.cast(self.buffer, ctypes.POINTER(store.wintypes.BYTE))
        self.credential.CredentialBlobSize = len(self.secret)
        ctypes.cast(result, ctypes.POINTER(ctypes.POINTER(store._CREDENTIALW)))[0] = ctypes.pointer(self.credential)
        return True

    def CredFree(self, result):
        self.freed = True
        self.freed_blob = bytes(self.buffer)

    def CredDeleteW(self, target, kind, flags):
        self.deleted = (target, kind, flags)
        return self.read_success


class CredentialStoreTests(unittest.TestCase):
    def test_endpoint_normalization_and_target_privacy(self):
        first = store._target_name(" HTTPS://API.Example.COM:443/v1/ ")
        self.assertEqual(first, store._target_name("https://api.example.com/v1"))
        self.assertEqual(store._target_name("http://localhost:80/"), store._target_name("http://localhost"))
        self.assertEqual(store._target_name("https://example.com/v1#local-fragment"),
                         store._target_name("https://example.com/v1"))
        self.assertTrue(first.startswith("PaperDesk/API/v1/"))
        self.assertEqual(len(first.rsplit("/", 1)[1]), 64)
        self.assertNotIn("example", first)
        self.assertNotEqual(first, store._target_name("https://api.example.com/v2"))
        self.assertNotEqual(first, store._target_name("http://api.example.com/v1"))
        self.assertNotEqual(first, store._target_name("https://api.example.com:444/v1"))
        self.assertNotEqual(store._target_name("https://api.example.com/v1?tenant=a"),
                            store._target_name("https://api.example.com/v1?tenant=b"))

    def test_invalid_url_errors_never_echo_input(self):
        for value in ["", "ftp://example.test", "https://name:dummy-secret@example.test",
                      "https://example.test:bad", "https://bad host.test"]:
            with self.subTest(value=value):
                with self.assertRaises(store.CredentialStoreError) as raised:
                    store._target_name(value)
                self.assertNotIn("dummy-secret", str(raised.exception))

    def test_save_uses_generic_local_user_entry_and_wipes_transfer_buffer(self):
        fake = FakeCredentials()
        with patch.object(store, "_get_api", return_value=fake):
            store.save_key("https://test.invalid/v1", "dummy-密钥-𝑥")
        credential = fake.written.contents
        self.assertEqual(fake.written_secret, "dummy-密钥-𝑥".encode("utf-8"))
        self.assertEqual(credential.Type, 1)
        self.assertEqual(credential.Persist, 2)
        self.assertEqual(credential.UserName, "PaperDesk")
        self.assertEqual(credential.TargetName, store._target_name("https://test.invalid/v1"))
        self.assertEqual(ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize),
                         b"\0" * credential.CredentialBlobSize)

    def test_read_returns_key_and_always_wipes_and_frees_windows_buffer(self):
        fake = FakeCredentials("dummy-密钥-𝑥".encode("utf-8"))
        with patch.object(store, "_get_api", return_value=fake):
            self.assertEqual(store.load_key("https://test.invalid"), "dummy-密钥-𝑥")
        self.assertTrue(fake.freed)
        self.assertEqual(fake.freed_blob, b"\0" * len(fake.secret))

    def test_status_checks_metadata_wipes_native_blob_and_never_loads_secret(self):
        # Invalid UTF-8 still has valid stored metadata, proving status does
        # not decode the key. Both native buffer acquisition and wipe are real.
        fake = FakeCredentials(b"dummy-invalid-encoding\xff")
        with patch.object(store, "_get_api", return_value=fake), \
                patch.object(store, "load_key") as load, \
                patch.object(store.ctypes, "string_at") as copy:
            self.assertTrue(store.has_key("https://test.invalid/v1"))
        load.assert_not_called()
        copy.assert_not_called()
        self.assertEqual(fake.credential.TargetName, store._target_name("https://test.invalid/v1"))
        self.assertEqual(fake.freed_blob, b"\0" * len(fake.secret))

    def test_missing_read_and_delete_are_normal(self):
        fake = FakeCredentials(read_success=False)
        with patch.object(store, "_get_api", return_value=fake), patch.object(store.ctypes, "get_last_error", return_value=1168, create=True):
            self.assertEqual(store.load_key("https://test.invalid"), "")
            self.assertFalse(store.has_key("https://test.invalid"))
            self.assertFalse(store.delete_key("https://test.invalid"))
        self.assertFalse(fake.freed)

    def test_delete_is_scoped_to_current_endpoint_target(self):
        fake = FakeCredentials()
        with patch.object(store, "_get_api", return_value=fake):
            self.assertTrue(store.delete_key("https://test.invalid/v2"))
        self.assertEqual(fake.deleted, (store._target_name("https://test.invalid/v2"), 1, 0))

    def test_write_failure_is_sanitized_and_still_wipes_buffer(self):
        fake = FakeCredentials(write_success=False)
        with patch.object(store, "_get_api", return_value=fake), patch.object(store.ctypes, "get_last_error", return_value=5, create=True):
            with self.assertRaises(store.CredentialStoreError) as raised:
                store.save_key("https://test.invalid", "dummy-private-input")
        self.assertNotIn("dummy-private-input", str(raised.exception))
        self.assertIn("5", str(raised.exception))
        credential = fake.written.contents
        self.assertEqual(ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize),
                         b"\0" * credential.CredentialBlobSize)

    def test_invalid_read_data_is_freed_without_echoing_secret(self):
        fake = FakeCredentials(b"dummy-private-input\xff")
        with patch.object(store, "_get_api", return_value=fake):
            with self.assertRaises(store.CredentialStoreError) as raised:
                store.load_key("https://test.invalid")
        self.assertNotIn("dummy-private-input", str(raised.exception))
        self.assertTrue(fake.freed)
        self.assertIsNone(raised.exception.__context__)

    def test_empty_and_oversized_keys_never_reach_windows(self):
        fake = FakeCredentials()
        with patch.object(store, "_get_api", return_value=fake):
            for key in ["", " ", "x" * 2561]:
                with self.assertRaises(store.CredentialStoreError):
                    store.save_key("https://test.invalid", key)
        self.assertFalse(hasattr(fake, "written"))

    def test_non_windows_fails_explicitly_without_loading_dll(self):
        with patch.object(store.os, "name", "posix"):
            with self.assertRaisesRegex(store.CredentialStoreError, "Windows"):
                store.load_key("https://test.invalid")


if __name__ == "__main__":
    unittest.main()
