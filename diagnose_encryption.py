"""
Script de diagnóstico para problemas de encriptación
Ayuda a identificar problemas con claves de encriptación
"""

import os
import base64
from pathlib import Path
from cryptography.fernet import Fernet
from crypto_utils import CryptoManager

def diagnose_encryption():
    """Diagnostica problemas con la encriptación"""
    print("=" * 60)
    print("DIAGNÓSTICO DE ENCRIPTACIÓN")
    print("=" * 60)
    print()
    
    # 1. Verificar claves disponibles
    print("[1] Verificando claves disponibles...")
    env_key = os.getenv('ENCRYPTION_KEY')
    key_file = Path('.encryption_key')
    
    if env_key:
        print(f"  ✓ Variable de entorno ENCRYPTION_KEY está configurada")
        print(f"    Longitud: {len(env_key)} caracteres")
        if len(env_key) == 44:
            print(f"    ✓ Longitud correcta (44 caracteres)")
        else:
            print(f"    ✗ Longitud incorrecta (esperado: 44)")
    else:
        print(f"  ✗ Variable de entorno ENCRYPTION_KEY NO está configurada")
    
    if key_file.exists():
        key_data = key_file.read_bytes().strip()
        key_str = key_data.decode('utf-8').strip()
        print(f"  ✓ Archivo .encryption_key existe")
        print(f"    Longitud: {len(key_str)} caracteres")
        if len(key_str) == 44:
            print(f"    ✓ Longitud correcta (44 caracteres)")
        else:
            print(f"    ✗ Longitud incorrecta (esperado: 44)")
    else:
        print(f"  ✗ Archivo .encryption_key NO existe")
    
    print()
    
    # 2. Verificar qué clave se está usando
    print("[2] Verificando qué clave se está usando...")
    try:
        key_bytes = CryptoManager._get_encryption_key()
        print(f"  ✓ Clave obtenida correctamente")
        print(f"    Tamaño: {len(key_bytes)} bytes")
        if len(key_bytes) == 44:
            print(f"    ✓ Tamaño correcto (44 bytes en base64)")
        else:
            print(f"    ✗ Tamaño incorrecto (esperado: 44 bytes)")
        
        # Intentar crear un objeto Fernet
        try:
            fernet = Fernet(key_bytes)
            print(f"    ✓ Clave válida para Fernet")
        except Exception as e:
            print(f"    ✗ Clave NO válida para Fernet: {e}")
    except Exception as e:
        print(f"  ✗ Error obteniendo clave: {e}")
    
    print()
    
    # 3. Probar encriptación/desencriptación
    print("[3] Probando encriptación/desencriptación...")
    try:
        test_value = "test_value_123"
        encrypted = CryptoManager.encrypt(test_value)
        print(f"  ✓ Encriptación exitosa")
        print(f"    Valor original: {test_value}")
        print(f"    Valor encriptado: {encrypted[:50]}...")
        
        decrypted = CryptoManager.decrypt(encrypted)
        if decrypted == test_value:
            print(f"  ✓ Desencriptación exitosa")
            print(f"    Valor desencriptado: {decrypted}")
        else:
            print(f"  ✗ Desencriptación falló: valores no coinciden")
            print(f"    Esperado: {test_value}")
            print(f"    Obtenido: {decrypted}")
    except Exception as e:
        print(f"  ✗ Error en prueba: {e}")
    
    print()
    
    # 4. Verificar valores en config.json
    print("[4] Verificando valores encriptados en config.json...")
    config_file = Path('config.json')
    if config_file.exists():
        import json
        with open(config_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Buscar valores encriptados
        encrypted_count = 0
        failed_count = 0
        
        def check_encrypted(data, path=""):
            nonlocal encrypted_count, failed_count
            if isinstance(data, dict):
                for key, value in data.items():
                    current_path = f"{path}.{key}" if path else key
                    if isinstance(value, dict):
                        check_encrypted(value, current_path)
                    elif isinstance(value, str) and value.startswith('ENCRYPTED:'):
                        encrypted_count += 1
                        try:
                            decrypted = CryptoManager.decrypt(value)
                            print(f"  ✓ {current_path}: desencriptado correctamente")
                        except Exception as e:
                            failed_count += 1
                            print(f"  ✗ {current_path}: ERROR - {e}")
        
        check_encrypted(config)
        print(f"  Total valores encriptados: {encrypted_count}")
        print(f"  Valores que fallan: {failed_count}")
        print(f"  Valores exitosos: {encrypted_count - failed_count}")
    else:
        print(f"  ✗ Archivo config.json no encontrado")
    
    print()
    print("=" * 60)
    print("RECOMENDACIONES:")
    print("=" * 60)
    
    if failed_count > 0:
        print()
        print("⚠️  Hay valores encriptados que no se pueden desencriptar con la clave actual.")
        print()
        print("Opciones:")
        print("1. Si tienes la clave antigua que se usó para encriptar:")
        print("   - Exporta la clave antigua: export ENCRYPTION_KEY='clave_antigua'")
        print("   - Ejecuta: python change_encryption_key.py")
        print("   - Esto reencriptará todos los valores con la nueva clave")
        print()
        print("2. Si NO tienes la clave antigua:")
        print("   - Necesitarás reencriptar manualmente los valores:")
        print("   - Edita config.json y reemplaza los valores ENCRYPTED: con nuevos valores")
        print("   - Usa: python encrypt_config.py para encriptar nuevos valores")
        print()
    else:
        print("✓ Todo parece estar funcionando correctamente!")
    
    print()

if __name__ == "__main__":
    diagnose_encryption()






