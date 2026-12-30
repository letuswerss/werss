import hashlib
import hmac
import os
import unittest
from unittest.mock import patch

from core.file import FileCrypto


class FileCryptoSecurityTests(unittest.TestCase):
    def test_ciphertext_does_not_contain_plaintext(self):
        plaintext = "需要加密的敏感配置：password=不要泄露"
        encrypted = FileCrypto("correct horse battery staple").encrypt(plaintext.encode())

        self.assertNotIn(plaintext.encode(), encrypted)
        self.assertNotEqual(encrypted, plaintext.encode())

    def test_encrypt_decrypt_round_trip(self):
        crypto = FileCrypto("correct horse battery staple")
        plaintext = "中文 and binary \x00\xff".encode()

        self.assertEqual(crypto.decrypt(crypto.encrypt(plaintext)), plaintext)

    def test_tampered_ciphertext_is_rejected(self):
        crypto = FileCrypto("correct horse battery staple")
        encrypted = bytearray(crypto.encrypt(b"secret"))
        encrypted[-1] ^= 0x01

        with self.assertRaises(ValueError):
            crypto.decrypt(bytes(encrypted))

    def test_legacy_hmac_plaintext_format_remains_readable(self):
        key = hashlib.sha256(b"legacy-password").digest()
        plaintext = b"legacy secret"
        legacy = hmac.new(key, plaintext, hashlib.sha256).digest() + plaintext

        self.assertEqual(FileCrypto("legacy-password").decrypt(legacy), plaintext)

    def test_config_encryption_requires_explicit_key(self):
        from core.config import Config

        config = Config.__new__(Config)
        config.encryption_enabled = True
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                config._init_encryption()

    def test_config_encryption_uses_text_safe_encoding(self):
        from core.config import Config

        config = Config.__new__(Config)
        config.encryption_enabled = True
        config.crypto = FileCrypto("config-password")

        encrypted = config._encrypt("敏感配置")
        self.assertIsInstance(encrypted, str)
        self.assertNotEqual(encrypted, "敏感配置")
        self.assertEqual(config._decrypt(encrypted), "敏感配置")


if __name__ == "__main__":
    unittest.main()
