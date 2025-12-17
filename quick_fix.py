#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Script rápido para reemplazar valores encriptados"""

from crypto_utils import CryptoManager
import json

# Generar valores encriptados
pwd_enc = CryptoManager.encrypt('changeme_password')
secret_enc = CryptoManager.encrypt('changeme_client_secret')
test_enc = CryptoManager.encrypt('changeme_test_client_secret')

# Cargar config
with open('config.json', 'r', encoding='utf-8') as f:
    config = json.load(f)

# Actualizar valores
config['singlestore']['password'] = pwd_enc
config['connectapi']['client_secret'] = secret_enc
config['mock_server']['credentials']['test_client'] = test_enc

# Guardar
with open('config.json', 'w', encoding='utf-8') as f:
    json.dump(config, f, indent=2, ensure_ascii=False)

print("✓ Valores actualizados:")
print(f"  Password: {pwd_enc[:50]}...")
print(f"  Secret: {secret_enc[:50]}...")
print(f"  Test: {test_enc[:50]}...")






