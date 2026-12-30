import hashlib
import hmac
import os
from base64 import b64encode

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class FileCrypto:
    """使用 AES-256-GCM 加密本地敏感文件。

    新格式为 ``WERSSENC1\\0`` + 12 字节 nonce + ciphertext/tag。
    旧版本只写了 HMAC + 明文，解密仍保留只读兼容，避免历史配置无法读取。
    """

    MAGIC = b"WERSSENC1\x00"
    NONCE_SIZE = 12

    def __init__(self, password: str):
        """初始化加密器；password 为 None 时跳过加解密。"""
        if password is not None and not isinstance(password, str):
            raise TypeError("password 必须是字符串或 None")
        self.key = hashlib.sha256(password.encode("utf-8")).digest() if password is not None else None

    def encrypt(self, data: bytes) -> bytes:
        """加密数据，输出二进制密文。"""
        if self.key is None:
            return data
        if not isinstance(data, bytes):
            raise TypeError("data 必须是 bytes")
        nonce = os.urandom(self.NONCE_SIZE)
        ciphertext = AESGCM(self.key).encrypt(nonce, data, self.MAGIC)
        return self.MAGIC + nonce + ciphertext

    def decrypt(self, encrypted_data: bytes) -> bytes:
        """解密新格式密文；兼容读取旧版 HMAC + 明文格式。"""
        if self.key is None:
            return encrypted_data
        if not isinstance(encrypted_data, bytes):
            raise TypeError("encrypted_data 必须是 bytes")

        if encrypted_data.startswith(self.MAGIC):
            nonce_start = len(self.MAGIC)
            nonce_end = nonce_start + self.NONCE_SIZE
            if len(encrypted_data) <= nonce_end:
                raise ValueError("Invalid encrypted data")
            nonce = encrypted_data[nonce_start:nonce_end]
            ciphertext = encrypted_data[nonce_end:]
            try:
                return AESGCM(self.key).decrypt(nonce, ciphertext, self.MAGIC)
            except Exception as exc:
                raise ValueError("MAC verification failed") from exc

        # 旧格式：32 字节 HMAC + 明文。仅用于读取历史文件。
        if len(encrypted_data) < 32:
            raise ValueError("Invalid encrypted data")
        mac = encrypted_data[:32]
        data = encrypted_data[32:]
        expected = hmac.new(self.key, data, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected):
            raise ValueError("MAC verification failed")
        return data

    def encrypt_to_file(self, file_path: str, data: bytes):
        """加密数据并存储到文件。"""
        encrypted_data = self.encrypt(data)
        with open(file_path, "wb") as file:
            file.write(encrypted_data)

    def decrypt_from_file(self, file_path: str) -> bytes:
        """从文件读取并解密数据。"""
        with open(file_path, "rb") as file:
            return self.decrypt(file.read())


if __name__ == "__main__":
    # 示例密码只用于本地演示，真实凭据必须从环境变量读取。
    password = os.environ.get("FILE_CRYPTO_PASSWORD")
    if not password:
        raise SystemExit("请设置 FILE_CRYPTO_PASSWORD 后再运行示例")
    crypto = FileCrypto(password)
    original_text = "这是一段需要加密的敏感数据"

    encrypted_data = crypto.encrypt(original_text.encode("utf-8"))
    print(f"原始数据: {original_text}")
    print(f"加密后数据: {b64encode(encrypted_data).decode('utf-8')}")
    print(f"解密后数据: {crypto.decrypt(encrypted_data).decode('utf-8')}")
