"""
Script para arreglar archivos MP4 moviendo el moov atom al principio.
Esto soluciona el error "moov atom not found" que ocurre cuando
el moov atom está al final del archivo.

Uso:
    python fix_mp4_files.py
    
Opciones:
    --dry-run: Solo muestra qué archivos se arreglarían sin hacer cambios
    --backup: Crea backups de los archivos originales antes de arreglarlos
"""

import os
import sys
import argparse
import shutil
from pathlib import Path
from typing import List

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from utils import fix_mp4_moov_atom


def get_mp4_files(directory: Path) -> List[Path]:
    """
    Obtiene todos los archivos MP4 del directorio
    
    Args:
        directory: Directorio donde buscar archivos MP4
        
    Returns:
        Lista de paths a archivos MP4
    """
    mp4_files = []
    
    if not directory.exists():
        print(f"[ERROR] El directorio {directory} no existe")
        return mp4_files
    
    for file_path in directory.iterdir():
        if file_path.is_file() and file_path.suffix.lower() == '.mp4':
            mp4_files.append(file_path)
    
    return sorted(mp4_files)


def fix_mp4_file(
    mp4_file: Path,
    backup: bool = False,
    dry_run: bool = False
) -> bool:
    """
    Arregla un archivo MP4 moviendo el moov atom al principio
    
    Args:
        mp4_file: Path al archivo MP4
        backup: Si True, crea un backup antes de arreglar
        dry_run: Si True, solo muestra qué haría sin ejecutar
        
    Returns:
        True si se arregló correctamente, False en caso contrario
    """
    if dry_run:
        print(f"  [DRY-RUN] Arreglaría: {mp4_file.name}")
        return True
    
    # Crear backup si se solicita
    if backup:
        backup_path = mp4_file.with_suffix('.mp4.backup')
        print(f"  Creando backup: {backup_path.name}...")
        shutil.copy2(mp4_file, backup_path)
    
    # Arreglar el archivo
    print(f"  Arreglando: {mp4_file.name}...")
    fixed_path = fix_mp4_moov_atom(str(mp4_file))
    
    if fixed_path == str(mp4_file):
        print(f"  [OK] Archivo arreglado: {mp4_file.name}")
        return True
    else:
        print(f"  [WARNING] No se pudo arreglar completamente: {mp4_file.name}")
        return False


def main():
    """Función principal"""
    parser = argparse.ArgumentParser(
        description='Arregla archivos MP4 moviendo el moov atom al principio'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Solo muestra qué archivos se arreglarían sin hacer cambios'
    )
    parser.add_argument(
        '--backup',
        action='store_true',
        help='Crea backups de los archivos originales antes de arreglarlos'
    )
    parser.add_argument(
        '--directory',
        type=str,
        default=None,
        help='Directorio donde están los archivos MP4 (default: mock_data/audios)'
    )
    
    args = parser.parse_args()
    
    # Determinar directorio
    if args.directory:
        target_dir = Path(args.directory)
    else:
        root_dir = Path(__file__).parent
        target_dir = root_dir / 'mock_data' / 'audios'
    
    print("=" * 60)
    print("ARREGLADOR DE ARCHIVOS MP4")
    print("=" * 60)
    print()
    print(f"Directorio: {target_dir}")
    print(f"Modo: {'DRY-RUN' if args.dry_run else 'PROCESAMIENTO REAL'}")
    print(f"Backup: {'Sí' if args.backup else 'No'}")
    print()
    
    # Obtener archivos MP4
    mp4_files = get_mp4_files(target_dir)
    
    if not mp4_files:
        print("[ERROR] No se encontraron archivos MP4 en el directorio")
        return 1
    
    print(f"Se encontraron {len(mp4_files)} archivo(s) MP4:")
    for i, mp4_file in enumerate(mp4_files, 1):
        print(f"  {i}. {mp4_file.name}")
    print()
    
    # Arreglar cada archivo
    fixed_count = 0
    for i, mp4_file in enumerate(mp4_files, 1):
        print(f"[{i}/{len(mp4_files)}] {mp4_file.name}")
        if fix_mp4_file(mp4_file, backup=args.backup, dry_run=args.dry_run):
            fixed_count += 1
        print()
    
    # Resumen
    print("=" * 60)
    print("RESUMEN")
    print("=" * 60)
    print(f"Total de archivos MP4 encontrados: {len(mp4_files)}")
    if not args.dry_run:
        print(f"Archivos arreglados: {fixed_count}")
        if args.backup:
            print(f"Backups creados: {fixed_count}")
    else:
        print(f"Archivos que se arreglarían: {len(mp4_files)}")
    print()
    print("NOTA: Los archivos MP4 ahora deberían procesarse correctamente con ffmpeg")
    print()
    
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n[INFO] Procesamiento cancelado por el usuario")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Error inesperado: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)





