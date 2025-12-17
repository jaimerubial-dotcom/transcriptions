"""
Script para procesar archivos de audio de la carpeta mock_data/audios
en paralelo usando Celery/RabbitMQ.

Este script lee todos los archivos de audio de mock_data/audios y los envía
al sistema de procesamiento, que los procesará en paralelo usando RabbitMQ.

Uso:
    python process_mock_audios.py
    
Opciones:
    --copy: Copia los archivos a uploaded_recordings antes de procesarlos
    --dry-run: Solo muestra qué archivos se procesarían sin enviarlos
    --limit N: Procesa solo los primeros N archivos
"""

import os
import sys
import argparse
from pathlib import Path
from typing import List, Optional

# Agregar el directorio raíz al path para importar módulos
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from config import get_config
from utils import convert_to_wav
from global_variables import BASE_DATA_UPLOADED_RECORDINGS_DIRECTORY
from werkzeug.utils import secure_filename

# Configurar Celery ANTES de importar tasks
# tasks.py ahora maneja la creación de Celery si es necesario,
# pero podemos configurarlo aquí para asegurar que use la configuración correcta
from config import get_config

# Obtener configuración (tasks.py también la usará si necesita crear Celery)
config = get_config()

# Ahora importar tasks - tasks.py creará su propia instancia de Celery si es necesario
# usando la configuración desde config.json
from tasks import process_audio, celery_app

# IMPORTANTE: Establecer la aplicación de Celery como la actual
# Esto asegura que 'from celery import current_app' funcione correctamente
# cuando se usa desde este script standalone
if celery_app:
    # Usar set_current() para establecer el thread-local context
    celery_app.set_current()
    print("[DEBUG] Celery application context establecido correctamente")


def get_mock_audio_files(mock_audios_dir: Path) -> List[Path]:
    """
    Obtiene todos los archivos de audio de la carpeta mock_data/audios
    
    Args:
        mock_audios_dir: Directorio donde están los archivos de audio mock
        
    Returns:
        Lista de paths a archivos de audio
    """
    allowed_extensions = {'.mp4', '.wav', '.mp3', '.m4a', '.flac', '.ogg'}
    audio_files = []
    
    if not mock_audios_dir.exists():
        print(f"[ERROR] El directorio {mock_audios_dir} no existe")
        return audio_files
    
    for file_path in mock_audios_dir.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in allowed_extensions:
            audio_files.append(file_path)
    
    return sorted(audio_files)


def process_mock_audio_file(
    audio_file: Path,
    copy_to_uploaded: bool = False,
    dry_run: bool = False
) -> Optional[str]:
    """
    Procesa un archivo de audio mock enviándolo a Celery
    
    Args:
        audio_file: Path al archivo de audio
        copy_to_uploaded: Si True, copia el archivo a uploaded_recordings primero
        dry_run: Si True, solo muestra qué haría sin ejecutar
        
    Returns:
        task_id si se envió la tarea, None si fue dry_run
    """
    filename = secure_filename(audio_file.name)
    
    if dry_run:
        print(f"  [DRY-RUN] Procesaría: {filename}")
        return None
    
    # Decidir qué archivo usar
    if copy_to_uploaded:
        # Copiar a uploaded_recordings
        dest_path = Path(BASE_DATA_UPLOADED_RECORDINGS_DIRECTORY) / filename
        print(f"  Copiando {filename} a {dest_path}...")
        import shutil
        shutil.copy2(audio_file, dest_path)
        file_to_process = dest_path
    else:
        # Usar el archivo directamente desde mock_data
        file_to_process = audio_file
    
    # Convertir a WAV
    print(f"  Convirtiendo {filename} a WAV...")
    audio_path = convert_to_wav(str(file_to_process))
    
    if not audio_path:
        print(f"  [ERROR] No se pudo convertir {filename}")
        return None
    
    # Enviar a Celery para procesamiento en paralelo
    print(f"  Enviando {filename} a cola de procesamiento...")
    
    # CRITICO: Verificar y forzar que la tarea use la instancia de Celery correcta
    # Obtener la instancia de Celery de la tarea
    task_app = process_audio.app
    config = get_config()
    expected_broker = config.rabbitmq_broker_url
    
    if task_app:
        # Forzar que use la URL correcta ANTES de enviar
        task_app.conf.broker_url = expected_broker
        task_app.conf.broker = expected_broker
        task_app.set_default()
        task_app.set_current()  # Asegurar que el contexto esté establecido
        
        # Verificar usuario en URL
        if '@' in expected_broker:
            url_username = expected_broker.split('://')[1].split(':')[0]
            if url_username == config.rabbitmq_username:
                print(f"  [DEBUG] Usando usuario: {url_username}")
            else:
                print(f"  [ERROR] Usuario en URL ({url_username}) no coincide con configurado ({config.rabbitmq_username})")
                print(f"  [ERROR] URL del broker: {expected_broker.replace(f':{config.rabbitmq_password}', ':****')}")
    else:
        print(f"  [ERROR] No se pudo obtener la instancia de Celery de la tarea")
    
    # Enviar tarea - ahora deberia usar la URL correcta
    # La configuracion ya se forzo arriba en task_app
    task = process_audio.delay(audio_path, filename)
    print(f"  [OK] Tarea enviada - Task ID: {task.id}")
    
    return task.id


def main():
    """Función principal"""
    parser = argparse.ArgumentParser(
        description='Procesa archivos de audio de mock_data/audios en paralelo'
    )
    parser.add_argument(
        '--copy',
        action='store_true',
        help='Copia los archivos a uploaded_recordings antes de procesarlos'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Solo muestra qué archivos se procesarían sin enviarlos'
    )
    parser.add_argument(
        '--limit',
        type=int,
        help='Procesa solo los primeros N archivos'
    )
    
    args = parser.parse_args()
    
    # Obtener configuración
    config = get_config()
    root_dir = Path(__file__).parent
    mock_audios_dir = root_dir / 'mock_data' / 'audios'
    
    print("=" * 60)
    print("PROCESADOR DE AUDIOS MOCK")
    print("=" * 60)
    print()
    print(f"Directorio de audios mock: {mock_audios_dir}")
    print(f"Modo: {'DRY-RUN' if args.dry_run else 'PROCESAMIENTO REAL'}")
    print(f"Copiar archivos: {'Sí' if args.copy else 'No (usar directamente)'}")
    if args.limit:
        print(f"Límite: {args.limit} archivos")
    print()
    
    # Obtener archivos de audio
    audio_files = get_mock_audio_files(mock_audios_dir)
    
    if not audio_files:
        print("[ERROR] No se encontraron archivos de audio en mock_data/audios")
        return 1
    
    print(f"Se encontraron {len(audio_files)} archivo(s) de audio:")
    for i, audio_file in enumerate(audio_files, 1):
        print(f"  {i}. {audio_file.name}")
    print()
    
    # Aplicar límite si se especificó
    if args.limit:
        audio_files = audio_files[:args.limit]
        print(f"Procesando solo los primeros {len(audio_files)} archivo(s)...")
        print()
    
    # Procesar cada archivo
    task_ids = []
    for i, audio_file in enumerate(audio_files, 1):
        print(f"[{i}/{len(audio_files)}] Procesando: {audio_file.name}")
        task_id = process_mock_audio_file(
            audio_file,
            copy_to_uploaded=args.copy,
            dry_run=args.dry_run
        )
        if task_id:
            task_ids.append(task_id)
        print()
    
    # Resumen
    print("=" * 60)
    print("RESUMEN")
    print("=" * 60)
    print(f"Total de archivos encontrados: {len(get_mock_audio_files(mock_audios_dir))}")
    print(f"Archivos procesados: {len(audio_files)}")
    if not args.dry_run:
        print(f"Tareas enviadas: {len(task_ids)}")
        if task_ids:
            print()
            print("Task IDs enviados:")
            for task_id in task_ids:
                print(f"  - {task_id}")
            print()
            print("Para verificar el estado de las tareas:")
            config = get_config()
            flask_url = f"http://{config.flask_host}:{config.flask_port}"
            print(f"  - Visita: {flask_url}/check_task/<task_id>")
            print("  - O usa: celery -A tasks inspect active")
    print()
    print("NOTA: Los archivos se procesarán en paralelo usando RabbitMQ/Celery")
    print("      Puedes verificar el progreso en los logs de Celery o en la interfaz web")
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




