"""
Script para forzar que git detecte los cambios en archivos MP4 arreglados.

Cuando se arreglan archivos MP4 moviendo el moov atom, git puede no detectar
los cambios automáticamente. Este script fuerza a git a reconocer los cambios.

Uso:
    python git_add_fixed_mp4.py
    
Opciones:
    --dry-run: Solo muestra qué archivos se agregarían sin hacer cambios
    --commit: Hace commit automático después de agregar los archivos
    --message: Mensaje personalizado para el commit
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path
from typing import List

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))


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


def force_git_add(file_path: Path, dry_run: bool = False) -> bool:
    """
    Fuerza a git a detectar cambios en un archivo.
    Usa múltiples métodos agresivos para asegurar que git detecte los cambios.
    
    Args:
        file_path: Path relativo al archivo desde la raíz del repo
        dry_run: Si True, solo muestra qué haría sin ejecutar
        
    Returns:
        True si se agregó correctamente, False en caso contrario
    """
    if dry_run:
        print(f"  [DRY-RUN] Forzaría detección de cambios: {file_path}")
        return True
    
    try:
        # Método 1: Remover del índice y volver a agregar (fuerza detección)
        # Esto hace que git vea el archivo como nuevo
        try:
            subprocess.run(
                ["git", "rm", "--cached", str(file_path)],
                check=True,
                capture_output=True,
                text=True,
                cwd=root_dir
            )
            print(f"  Removido del índice: {file_path.name}")
        except subprocess.CalledProcessError:
            # Si no estaba en el índice, no pasa nada
            pass
        
        # Método 2: Forzar actualización del índice de git
        subprocess.run(
            ["git", "update-index", "--really-refresh", str(file_path)],
            check=False,  # No fallar si el archivo no está en el índice
            capture_output=True,
            text=True,
            cwd=root_dir
        )
        
        # Método 3: Invalidar el cache de git para este archivo
        subprocess.run(
            ["git", "update-index", "--assume-unchanged", str(file_path)],
            check=False,
            capture_output=True,
            text=True,
            cwd=root_dir
        )
        subprocess.run(
            ["git", "update-index", "--no-assume-unchanged", str(file_path)],
            check=False,
            capture_output=True,
            text=True,
            cwd=root_dir
        )
        
        # Método 4: Tocar el archivo para cambiar su timestamp
        # Esto fuerza a git a verlo como modificado
        full_path = root_dir / file_path
        if full_path.exists():
            import os
            import time
            # Cambiar timestamp del archivo
            os.utime(full_path, (time.time(), time.time()))
        
        # Método 5: Usar git add -f para forzar la adición
        result = subprocess.run(
            ["git", "add", "-f", str(file_path)],
            check=True,
            capture_output=True,
            text=True,
            cwd=root_dir
        )
        
        # Método 6: Verificar que git detecta el cambio
        status_result = subprocess.run(
            ["git", "status", "--short", str(file_path)],
            check=True,
            capture_output=True,
            text=True,
            cwd=root_dir
        )
        
        if status_result.stdout.strip():
            print(f"  [OK] Cambios detectados: {file_path.name}")
            print(f"      Estado: {status_result.stdout.strip()}")
        else:
            # Verificar con diff para ver si hay cambios
            diff_result = subprocess.run(
                ["git", "diff", "--cached", "--stat", str(file_path)],
                check=False,
                capture_output=True,
                text=True,
                cwd=root_dir
            )
            if diff_result.stdout.strip():
                print(f"  [OK] Cambios en staging: {file_path.name}")
            else:
                print(f"  [INFO] Archivo agregado (puede que git no muestre diff si el contenido binario es similar)")
        
        return True
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if hasattr(e, 'stderr') and e.stderr else str(e)
        print(f"  [ERROR] No se pudo agregar {file_path.name}: {error_msg}")
        return False


def main():
    """Función principal"""
    parser = argparse.ArgumentParser(
        description='Fuerza a git a detectar cambios en archivos MP4 arreglados'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Solo muestra qué archivos se agregarían sin hacer cambios'
    )
    parser.add_argument(
        '--commit',
        action='store_true',
        help='Hace commit automático después de agregar los archivos'
    )
    parser.add_argument(
        '--message',
        type=str,
        default='Fix MP4 files: move moov atom to beginning',
        help='Mensaje para el commit'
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
        target_dir = root_dir / 'mock_data' / 'audios'
    
    print("=" * 60)
    print("FORZAR GIT A DETECTAR CAMBIOS EN MP4")
    print("=" * 60)
    print()
    print(f"Directorio: {target_dir}")
    print(f"Modo: {'DRY-RUN' if args.dry_run else 'PROCESAMIENTO REAL'}")
    if args.commit:
        print(f"Commit automático: Sí")
        print(f"Mensaje: {args.message}")
    print()
    
    # Verificar que estamos en un repositorio git
    try:
        subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            check=True,
            capture_output=True,
            cwd=root_dir
        )
    except subprocess.CalledProcessError:
        print("[ERROR] No se encontró un repositorio git en el directorio actual")
        return 1
    
    # Obtener archivos MP4
    mp4_files = get_mp4_files(target_dir)
    
    if not mp4_files:
        print("[ERROR] No se encontraron archivos MP4 en el directorio")
        return 1
    
    print(f"Se encontraron {len(mp4_files)} archivo(s) MP4:")
    for i, mp4_file in enumerate(mp4_files, 1):
        # Obtener ruta relativa desde la raíz del repo
        rel_path = mp4_file.relative_to(root_dir)
        print(f"  {i}. {rel_path}")
    print()
    
    # Agregar cada archivo a git
    added_count = 0
    for i, mp4_file in enumerate(mp4_files, 1):
        rel_path = mp4_file.relative_to(root_dir)
        print(f"[{i}/{len(mp4_files)}] {rel_path}")
        if force_git_add(rel_path, dry_run=args.dry_run):
            added_count += 1
        print()
    
    # Resumen
    print("=" * 60)
    print("RESUMEN")
    print("=" * 60)
    print(f"Total de archivos MP4 encontrados: {len(mp4_files)}")
    if not args.dry_run:
        print(f"Archivos agregados a git: {added_count}")
        
        # Verificar estado
        try:
            result = subprocess.run(
                ["git", "status", "--short", str(target_dir.relative_to(root_dir))],
                check=True,
                capture_output=True,
                text=True,
                cwd=root_dir
            )
            if result.stdout.strip():
                print()
                print("Archivos modificados detectados por git:")
                print(result.stdout)
            else:
                print()
                print("NOTA: Git puede no mostrar cambios si los archivos ya estaban en el repositorio")
                print("      y el contenido binario es similar. Los archivos fueron agregados con -f")
        except:
            pass
        
        # Hacer commit si se solicita
        if args.commit and added_count > 0:
            print()
            print("Haciendo commit...")
            try:
                subprocess.run(
                    ["git", "commit", "-m", args.message],
                    check=True,
                    capture_output=True,
                    text=True,
                    cwd=root_dir
                )
                print(f"[OK] Commit realizado: {args.message}")
            except subprocess.CalledProcessError as e:
                print(f"[ERROR] No se pudo hacer commit: {e.stderr}")
    else:
        print(f"Archivos que se agregarían: {len(mp4_files)}")
    
    print()
    print("NOTA: Si git aún no detecta cambios, puedes usar:")
    print("  git add -f mock_data/audios/*.mp4")
    print("  git commit -m 'Fix MP4 files: move moov atom to beginning'")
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





