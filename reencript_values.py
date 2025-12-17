"""
Script para reencriptar valores en config.json con la clave actual
Útil cuando los valores fueron encriptados con una clave diferente
"""

import json
import sys
from pathlib import Path
from crypto_utils import CryptoManager

def reencrypt_config_values(config_path: Path = None):
    """
    Reencripta valores en config.json que ya están encriptados
    Requiere que el usuario proporcione los valores originales (sin encriptar)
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
    print("REENCRIPTACIÓN DE VALORES EN CONFIG.JSON")
    print("=" * 60)
    print()
    print("Este script te permitirá reencriptar valores que ya están encriptados")
    print("con una clave diferente a la actual.")
    print()
    print("IMPORTANTE: Necesitarás proporcionar los valores ORIGINALES (sin encriptar)")
    print("para cada valor que quieras reencriptar.")
    print()
    print("Si no tienes los valores originales ahora, puedes:")
    print("  - Usar valores temporales/ejemplo (luego los cambiarás)")
    print("  - Obtenerlos de otra fuente (base de datos, otro entorno, etc.)")
    print("  - O simplemente presionar Enter para saltar ese valor")
    print()
    
    # Verificar que la clave actual funciona
    try:
        test_encrypted = CryptoManager.encrypt("test")
        CryptoManager.decrypt(test_encrypted)
        print("✓ Clave de encriptación actual es válida")
    except Exception as e:
        print(f"✗ Error con la clave actual: {e}")
        print("  Asegúrate de que ENCRYPTION_KEY o .encryption_key esté configurado correctamente")
        return False
    
    print()
    
    # Reencriptar singlestore.password
    if 'singlestore' in config and 'password' in config['singlestore']:
        password = config['singlestore']['password']
        if password and password.startswith('ENCRYPTED:'):
            print("[1] singlestore.password está encriptado")
            print("  Ingresa el valor original (o presiona Enter para saltar):")
            original_value = input("  > ").strip()
            if original_value:
                config['singlestore']['password'] = CryptoManager.encrypt(original_value)
                modified = True
                print("  ✓ Reencriptado correctamente")
            else:
                print("  Saltado (valor vacío)")
    
    # Reencriptar connectapi.client_secret
    if 'connectapi' in config and 'client_secret' in config['connectapi']:
        secret = config['connectapi']['client_secret']
        if secret and secret.startswith('ENCRYPTED:'):
            print("[2] connectapi.client_secret está encriptado")
            print("  Ingresa el valor original (o presiona Enter para saltar):")
            original_value = input("  > ").strip()
            if original_value:
                config['connectapi']['client_secret'] = CryptoManager.encrypt(original_value)
                modified = True
                print("  ✓ Reencriptado correctamente")
            else:
                print("  Saltado (valor vacío)")
    
    # Reencriptar mock_server.credentials
    if 'mock_server' in config and 'credentials' in config['mock_server']:
        credentials = config['mock_server']['credentials']
        if isinstance(credentials, dict):
            for cred_key, cred_value in list(credentials.items()):
                if isinstance(cred_value, str) and cred_value.startswith('ENCRYPTED:'):
                    print(f"[3] mock_server.credentials['{cred_key}'] está encriptado")
                    print(f"  Ingresa el valor original para '{cred_key}' (o presiona Enter para saltar):")
                    original_value = input("  > ").strip()
                    if original_value:
                        credentials[cred_key] = CryptoManager.encrypt(original_value)
                        modified = True
                        print("  ✓ Reencriptado correctamente")
                    else:
                        print("  Saltado (valor vacío)")
    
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
        print("IMPORTANTE: Verifica que los valores se desencripten correctamente:")
        print("  python -c \"from config import get_config; c = get_config(); print('OK' if c.singlestore_password else 'ERROR')\"")
        return True
    else:
        print("No se modificó ningún valor")
        return False

if __name__ == "__main__":
    try:
        reencrypt_config_values()
    except KeyboardInterrupt:
        print("\n\nOperación cancelada por el usuario")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)






