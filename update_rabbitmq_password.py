"""
Script para actualizar la contraseña de RabbitMQ en config.json
Permite establecer la contraseña en texto plano o encriptada
"""

import sys
import json
from pathlib import Path

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from crypto_utils import CryptoManager

def update_rabbitmq_password(password: str, encrypt: bool = False):
    """
    Actualiza la contraseña de RabbitMQ en config.json
    
    Args:
        password: Contraseña en texto plano
        encrypt: Si True, encripta la contraseña antes de guardarla
    """
    config_path = root_dir / 'config.json'
    
    if not config_path.exists():
        print(f"[ERROR] No se encontró config.json en {config_path}")
        return False
    
    # Leer configuración actual
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    # Preparar la contraseña
    if encrypt:
        try:
            encrypted_password = CryptoManager.encrypt(password)
            final_password = f"ENCRYPTED:{encrypted_password}"
            print(f"[INFO] Contraseña encriptada correctamente")
        except Exception as e:
            print(f"[ERROR] No se pudo encriptar la contraseña: {e}")
            return False
    else:
        final_password = password
        print(f"[INFO] Contraseña guardada en texto plano")
    
    # Actualizar configuración
    if 'rabbitmq' not in config:
        config['rabbitmq'] = {}
    
    config['rabbitmq']['password'] = final_password
    
    # Guardar configuración
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"[OK] Contraseña de RabbitMQ actualizada en config.json")
        return True
    except Exception as e:
        print(f"[ERROR] No se pudo guardar config.json: {e}")
        return False

def main():
    """Función principal"""
    print("=" * 70)
    print("ACTUALIZAR CONTRASEÑA DE RABBITMQ")
    print("=" * 70)
    print()
    
    # Solicitar contraseña
    print("Ingresa la contraseña de RabbitMQ:")
    print("  (Presiona Enter para cancelar)")
    password = input("> ").strip()
    
    if not password:
        print("[INFO] Operación cancelada")
        return 0
    
    # Preguntar si encriptar
    print()
    print("¿Deseas encriptar la contraseña? (s/n):")
    encrypt_input = input("> ").strip().lower()
    encrypt = encrypt_input in ['s', 'si', 'sí', 'y', 'yes']
    
    # Actualizar contraseña
    if update_rabbitmq_password(password, encrypt=encrypt):
        print()
        print("[OK] Configuración actualizada correctamente")
        print()
        print("Próximos pasos:")
        print("  1. Verifica la configuración: python test_rabbitmq_config.py")
        print("  2. Prueba la conexión: python process_mock_audios.py --limit 1")
        return 0
    else:
        print()
        print("[ERROR] No se pudo actualizar la contraseña")
        return 1

if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n[INFO] Cancelado por el usuario")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)





