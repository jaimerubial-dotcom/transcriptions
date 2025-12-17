"""
Script simple para actualizar valores encriptados con valores originales
"""

import json
import sys
from pathlib import Path
from crypto_utils import CryptoManager

def update_values():
    config_path = Path('config.json')
    
    # Cargar configuración
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    print("=" * 60)
    print("ACTUALIZAR VALORES ENCRIPTADOS")
    print("=" * 60)
    print()
    print("Ingresa los valores ORIGINALES (sin encriptar) para cada campo.")
    print("Presiona Enter para mantener el valor actual o usar 'changeme_*'")
    print()
    
    # Verificar clave
    try:
        CryptoManager.encrypt("test")
        print("✓ Clave de encriptación válida")
    except Exception as e:
        print(f"✗ Error: {e}")
        return
    
    print()
    
    # singlestore.password
    if 'singlestore' in config and 'password' in config['singlestore']:
        print("[1] singlestore.password")
        print(f"    Valor actual encriptado: {config['singlestore']['password'][:50]}...")
        new_value = input("    Ingresa el valor original (o Enter para 'changeme_password'): ").strip()
        if not new_value:
            new_value = 'changeme_password'
        config['singlestore']['password'] = CryptoManager.encrypt(new_value)
        print(f"    ✓ Actualizado")
        print()
    
    # connectapi.client_secret
    if 'connectapi' in config and 'client_secret' in config['connectapi']:
        print("[2] connectapi.client_secret")
        print(f"    Valor actual encriptado: {config['connectapi']['client_secret'][:50]}...")
        new_value = input("    Ingresa el valor original (o Enter para 'changeme_client_secret'): ").strip()
        if not new_value:
            new_value = 'changeme_client_secret'
        config['connectapi']['client_secret'] = CryptoManager.encrypt(new_value)
        print(f"    ✓ Actualizado")
        print()
    
    # mock_server.credentials
    if 'mock_server' in config and 'credentials' in config['mock_server']:
        credentials = config['mock_server']['credentials']
        if isinstance(credentials, dict):
            for cred_key, cred_value in list(credentials.items()):
                print(f"[3] mock_server.credentials['{cred_key}']")
                print(f"    Valor actual encriptado: {cred_value[:50]}...")
                new_value = input(f"    Ingresa el valor original para '{cred_key}' (o Enter para 'changeme_{cred_key}_secret'): ").strip()
                if not new_value:
                    new_value = f'changeme_{cred_key}_secret'
                credentials[cred_key] = CryptoManager.encrypt(new_value)
                print(f"    ✓ Actualizado")
                print()
    
    # Guardar
    backup_path = config_path.with_suffix('.json.backup')
    import shutil
    shutil.copy2(config_path, backup_path)
    print(f"✓ Backup creado: {backup_path}")
    
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Valores actualizados en {config_path}")
    print()
    print("Para verificar:")
    print("  python -c \"from config import get_config; c = get_config(); print('Password:', c.singlestore_password)\"")

if __name__ == "__main__":
    try:
        update_values()
    except KeyboardInterrupt:
        print("\n\nCancelado")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)






