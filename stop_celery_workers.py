"""
Script para detener todos los workers de Celery que estan corriendo
"""

import sys
import subprocess
from pathlib import Path

# Agregar el directorio raiz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

def stop_celery_workers():
    """Detiene todos los workers de Celery"""
    print("=" * 70)
    print("DETENER WORKERS DE CELERY")
    print("=" * 70)
    print()
    
    # Metodo 1: Usar celery control shutdown
    print("Metodo 1: Enviando comando shutdown a todos los workers...")
    try:
        result = subprocess.run(
            ['celery', '-A', 'tasks', 'control', 'shutdown'],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            print("[OK] Comando shutdown enviado")
            print(result.stdout)
        else:
            print("[INFO] No se encontraron workers activos o ya se detuvieron")
            print(result.stderr)
    except subprocess.CalledProcessError as e:
        print(f"[INFO] No se encontraron workers activos: {e.stderr if e.stderr else str(e)}")
    except FileNotFoundError:
        print("[ERROR] Celery no esta instalado o no esta en el PATH")
        return False
    except Exception as e:
        print(f"[WARNING] Error al enviar shutdown: {e}")
    
    print()
    
    # Metodo 2: Listar workers activos
    print("Metodo 2: Verificando workers activos...")
    try:
        result = subprocess.run(
            ['celery', '-A', 'tasks', 'inspect', 'active'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            print("[INFO] Aun hay workers activos:")
            print(result.stdout)
            print()
            print("Si los workers no se detienen, puedes:")
            print("  1. Encontrar el proceso con: ps aux | grep celery (Linux) o tasklist | findstr celery (Windows)")
            print("  2. Matar el proceso manualmente con kill <PID> (Linux) o taskkill /PID <PID> /F (Windows)")
        else:
            print("[OK] No hay workers activos")
    except Exception as e:
        print(f"[INFO] No se pudieron listar workers: {e}")
    
    return True

def main():
    """Funcion principal"""
    success = stop_celery_workers()
    print()
    print("=" * 70)
    if success:
        print("[OK] Proceso completado")
        print()
        print("Notas:")
        print("  - Si los workers no se detienen, busca el proceso manualmente")
        print("  - En Linux: ps aux | grep celery")
        print("  - En Windows: tasklist | findstr celery")
        print("  - Luego mata el proceso con kill <PID> o taskkill /PID <PID> /F")
        return 0
    else:
        print("[ERROR] No se pudo detener los workers")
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

