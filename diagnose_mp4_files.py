"""
Script para diagnosticar problemas con archivos MP4
Verifica si los archivos tienen problemas de moov atom o corrupción
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import List, Dict

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))


def check_mp4_file(mp4_file: Path) -> Dict[str, any]:
    """
    Verifica el estado de un archivo MP4 usando ffprobe
    
    Args:
        mp4_file: Path al archivo MP4
        
    Returns:
        Diccionario con información del diagnóstico
    """
    result = {
        'file': mp4_file.name,
        'exists': mp4_file.exists(),
        'size': mp4_file.stat().st_size if mp4_file.exists() else 0,
        'can_read': False,
        'has_moov_atom': False,
        'error': None,
        'ffprobe_output': None
    }
    
    if not mp4_file.exists():
        result['error'] = 'Archivo no existe'
        return result
    
    # Intentar leer con ffprobe
    try:
        probe_result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", str(mp4_file)],
            check=True,
            capture_output=True,
            text=True,
            timeout=30
        )
        result['can_read'] = True
        result['ffprobe_output'] = probe_result.stdout
        result['has_moov_atom'] = True  # Si ffprobe funciona, tiene moov atom
    except subprocess.CalledProcessError as e:
        result['error'] = e.stderr if e.stderr else str(e)
        if "moov atom not found" in result['error'].lower():
            result['has_moov_atom'] = False
        elif "invalid data" in result['error'].lower():
            result['error'] = "Datos inválidos/corruptos"
    except subprocess.TimeoutExpired:
        result['error'] = "Timeout al leer archivo"
    except Exception as e:
        result['error'] = f"Error inesperado: {e}"
    
    return result


def get_mp4_files(directory: Path) -> List[Path]:
    """Obtiene todos los archivos MP4 del directorio"""
    mp4_files = []
    if directory.exists():
        for file_path in directory.iterdir():
            if file_path.is_file() and file_path.suffix.lower() == '.mp4':
                mp4_files.append(file_path)
    return sorted(mp4_files)


def main():
    """Función principal"""
    root_dir = Path(__file__).parent
    mock_audios_dir = root_dir / 'mock_data' / 'audios'
    
    print("=" * 60)
    print("DIAGNÓSTICO DE ARCHIVOS MP4")
    print("=" * 60)
    print()
    print(f"Directorio: {mock_audios_dir}")
    print()
    
    # Obtener archivos MP4
    mp4_files = get_mp4_files(mock_audios_dir)
    
    if not mp4_files:
        print("[ERROR] No se encontraron archivos MP4")
        return 1
    
    print(f"Se encontraron {len(mp4_files)} archivo(s) MP4")
    print()
    
    # Diagnosticar cada archivo
    results = []
    for mp4_file in mp4_files:
        print(f"Verificando: {mp4_file.name}...")
        result = check_mp4_file(mp4_file)
        results.append(result)
        
        if result['can_read']:
            print(f"  ✓ Archivo OK - Se puede leer correctamente")
        else:
            print(f"  ✗ Problema detectado:")
            if not result['has_moov_atom']:
                print(f"    - Moov atom no encontrado")
            if result['error']:
                print(f"    - Error: {result['error'][:100]}")
        print()
    
    # Resumen
    print("=" * 60)
    print("RESUMEN")
    print("=" * 60)
    ok_count = sum(1 for r in results if r['can_read'])
    problem_count = len(results) - ok_count
    
    print(f"Total archivos: {len(results)}")
    print(f"Archivos OK: {ok_count}")
    print(f"Archivos con problemas: {problem_count}")
    print()
    
    if problem_count > 0:
        print("Archivos con problemas:")
        for result in results:
            if not result['can_read']:
                print(f"  - {result['file']}: {result['error']}")
        print()
        print("Recomendación: Ejecuta 'python fix_mp4_files.py' para arreglar los archivos")
    else:
        print("✓ Todos los archivos MP4 están OK")
    
    return 0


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





