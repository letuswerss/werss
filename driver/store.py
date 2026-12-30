from core.file import FileCrypto
from core.config import cfg
import json
import os
class KeyStore:
    key_file= "data/key.lic"
    def __init__(self):
        key = os.getenv("LIC_KEY") or os.getenv("ENCRYPTION_KEY") or cfg.get("safe.lic_key")
        if not key:
            raise RuntimeError("缺少 LIC_KEY/ENCRYPTION_KEY（或配置项 safe.lic_key），拒绝使用默认密钥")
        self.store = FileCrypto(key)
    def save(self,text):
        items=[]
        if type(text) != str:
            for  item in text:
                if item["domain"] ==".qq.com" :
                    continue
                items.append(item)
        text=json.dumps(items)
        self.store.encrypt_to_file(self.key_file, text.encode("utf-8"))
    def load(self):
        try:
            text=self.store.decrypt_from_file(self.key_file).decode("utf-8")
            items= json.loads(text)
            new_items=[]
            for  item in items:
                if "domain" in item:
                    del item["domain"]
                if item['name'] =="_clck":
                    continue
                if item['name'] =="token":
                    continue
                new_items.append(item)
            return new_items
        except:
            return ""
        
Store=KeyStore()