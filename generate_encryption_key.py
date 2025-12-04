"""
Script simple para generar una clave de encriptación
Uso: python generate_encryption_key.py
"""

from crypto_utils import generate_encryption_key
from pathlib import Path
import os

def main():
    print("=" * 60)
    print("Generador de Clave de Encriptación")
    print("=" * 60)
    print()
    
    # Generar clave
    key = generate_encryption_key()
    
    print("Clave generada exitosamente!")
    print()
    print("=" * 60)
    print("OPCIÓN 1: Variable de Entorno (Recomendado)")
    print("=" * 60)
    print()
    print("Linux/Mac:")
    print(f'  export ENCRYPTION_KEY="{key}"')
    print()
    print("Windows PowerShell:")
    print(f'  $env:ENCRYPTION_KEY="{key}"')
    print()
    print("Windows CMD:")
    print(f'  set ENCRYPTION_KEY={key}')
    print()
    print("=" * 60)
    print("OPCIÓN 2: Archivo .encryption_key")
    print("=" * 60)
    print()
    
    response = input("¿Guardar la clave en archivo .encryption_key? (s/n): ")
    if response.lower() == 's':
        key_file = Path(__file__).parent / '.encryption_key'
        # Verificar que la clave tiene exactamente 44 caracteres
        if len(key) != 44:
            print(f"[ERROR] La clave generada tiene {len(key)} caracteres, debería tener exactamente 44")
            print(f"[ERROR] Esto indica un problema con la generación de la clave")
            return
        # Guardar la clave (debe tener exactamente 44 caracteres)
        with open(key_file, 'wb') as f:
            f.write(key.encode())
        print(f"[OK] Clave guardada en: {key_file}")
        print(f"[INFO] Longitud de la clave guardada: {len(key)} caracteres")
        print()
        print("IMPORTANTE:")
        print("  - Este archivo está en .gitignore y NO se subirá al repositorio")
        print("  - Guarda una copia de esta clave de forma segura")
        print("  - Sin esta clave, NO podrás desencriptar los valores")
    else:
        print()
        print("Clave NO guardada en archivo.")
        print("Asegúrate de establecer la variable de entorno ENCRYPTION_KEY")
    
    print()
    print("=" * 60)
    print("Próximos pasos:")
    print("=" * 60)
    print("1. Establece la clave (variable de entorno o archivo)")
    print("2. Ejecuta: python encrypt_config.py")
    print("3. Los valores encriptados se guardarán en config.json")
    print()

if __name__ == '__main__':
    main()

