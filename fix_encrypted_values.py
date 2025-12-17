"""
Script para reemplazar valores encriptados con valores por defecto
Ejecuta automáticamente sin interacción
"""

import json
import sys
from pathlib import Path
from crypto_utils import CryptoManager

def fix_encrypted_values(config_path: Path = None):
    """
    Reemplaza valores encriptados con valores por defecto encriptados con la clave actual
    """
    if config_path is None:
        config_path = Path(__file__).parent / "config.json"
    
    if not config_path.exists():
        print(f"[ERROR] Archivo no encontrado: {config_path}")
        return False
    
    # Cargar configuración
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    modified = False
    
    print("=" * 60)
    print("REEMPLAZANDO VALORES ENCRIPTADOS")
    print("=" * 60)
    print()
    
    # Verificar que la clave actual funciona
    try:
        test_encrypted = CryptoManager.encrypt("test")
        CryptoManager.decrypt(test_encrypted)
        print("✓ Clave de encriptación actual es válida")
    except Exception as e:
        print(f"✗ Error con la clave actual: {e}")
        return False
    
    print()
    
    # Valores por defecto
    defaults = {
        'singlestore': {
            'password': 'changeme_password'
        },
        'connectapi': {
            'client_secret': 'changeme_client_secret'
        },
        'mock_server': {
            'credentials': {
                'test_client': 'changeme_test_client_secret'
            }
        }
    }
    
    # Reemplazar singlestore.password
    if 'singlestore' in config and 'password' in config['singlestore']:
        password = config['singlestore']['password']
        if password and password.startswith('ENCRYPTED:'):
            default_value = defaults['singlestore']['password']
            config['singlestore']['password'] = CryptoManager.encrypt(default_value)
            modified = True
            print(f"✓ singlestore.password reencriptado con valor por defecto: '{default_value}'")
    
    # Reemplazar connectapi.client_secret
    if 'connectapi' in config and 'client_secret' in config['connectapi']:
        secret = config['connectapi']['client_secret']
        if secret and secret.startswith('ENCRYPTED:'):
            default_value = defaults['connectapi']['client_secret']
            config['connectapi']['client_secret'] = CryptoManager.encrypt(default_value)
            modified = True
            print(f"✓ connectapi.client_secret reencriptado con valor por defecto: '{default_value}'")
    
    # Reemplazar mock_server.credentials
    if 'mock_server' in config and 'credentials' in config['mock_server']:
        credentials = config['mock_server']['credentials']
        if isinstance(credentials, dict):
            for cred_key, cred_value in list(credentials.items()):
                if isinstance(cred_value, str) and cred_value.startswith('ENCRYPTED:'):
                    default_value = defaults['mock_server']['credentials'].get(cred_key, f'changeme_{cred_key}')
                    credentials[cred_key] = CryptoManager.encrypt(default_value)
                    modified = True
                    print(f"✓ mock_server.credentials['{cred_key}'] reencriptado con valor por defecto: '{default_value}'")
    
    if modified:
        # Crear backup
        backup_path = config_path.with_suffix('.json.backup')
        import shutil
        shutil.copy2(config_path, backup_path)
        print()
        print(f"✓ Backup creado: {backup_path}")
        
        # Guardar cambios
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"✓ Valores reencriptados y guardados en {config_path}")
        print()
        print("IMPORTANTE: Estos son valores TEMPORALES (changeme_*)")
        print("Deberás cambiarlos por los valores reales cuando los tengas.")
        print()
        print("Para verificar que funciona:")
        print("  python -c \"from config import get_config; c = get_config(); print('Password:', c.singlestore_password)\"")
        return True
    else:
        print("No se encontraron valores encriptados para reemplazar")
        return False

if __name__ == "__main__":
    try:
        fix_encrypted_values()
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)






