"""
Script para iniciar múltiples workers de Celery, cada uno usando una GPU diferente.

Este script inicia N workers de Celery (donde N = número de GPUs disponibles),
asignando cada worker a una GPU específica usando CUDA_VISIBLE_DEVICES.

Uso:
    python start_celery_workers_multi_gpu.py
    
Opciones:
    --workers N: Número de workers a iniciar (default: número de GPUs)
    --gpus "0,1,2,3": Lista de GPUs a usar (default: todas las disponibles)
    --concurrency N: Concurrencia por worker (default: 1)
    --loglevel LEVEL: Nivel de log (default: info)
    --detach: Ejecutar workers en background (detached)
"""

import os
import sys
import subprocess
import argparse
import time
import signal
from pathlib import Path

try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    print("[WARNING] PyTorch not available. Cannot detect GPUs.")


def get_available_gpus():
    """
    Obtiene la lista de GPUs disponibles.
    
    Returns:
        Lista de IDs de GPU (0, 1, 2, ...) o lista vacía si no hay GPUs
    """
    if not TORCH_AVAILABLE:
        return []
    
    if not torch.cuda.is_available():
        return []
    
    num_gpus = torch.cuda.device_count()
    return list(range(num_gpus))


def start_celery_worker(gpu_id, concurrency=1, loglevel="info", detach=False):
    """
    Inicia un worker de Celery en una GPU específica.
    
    Args:
        gpu_id: ID de la GPU a usar (0, 1, 2, ...) o None para CPU
        concurrency: Número de tareas concurrentes por worker
        loglevel: Nivel de logging
        detach: Si True, ejecutar en background
    
    Returns:
        subprocess.Popen object o None si detach=False
    """
    # Configurar CUDA_VISIBLE_DEVICES para que solo vea esta GPU
    env = os.environ.copy()
    if gpu_id is not None:
        env['CUDA_VISIBLE_DEVICES'] = str(gpu_id)
    
    # Crear directorio para logs si no existe
    logs_dir = Path(__file__).parent / 'logs'
    logs_dir.mkdir(exist_ok=True)
    
    # Archivos de log para este worker
    if gpu_id is not None:
        log_file = logs_dir / f'celery_worker_gpu{gpu_id}.log'
        hostname = f"worker-gpu{gpu_id}@%h"
    else:
        log_file = logs_dir / 'celery_worker_cpu.log'
        hostname = "worker-cpu@%h"
    
    # Comando para iniciar el worker
    cmd = [
        sys.executable,  # Usar el mismo Python
        "-m", "celery",
        "-A", "tasks",
        "worker",
        "--loglevel", loglevel,
        "--concurrency", str(concurrency),
        f"--hostname={hostname}"  # Nombre único para cada worker
    ]
    
    print(f"[INFO] Starting Celery worker for GPU {gpu_id if gpu_id is not None else 'CPU'}...")
    print(f"       Command: {' '.join(cmd)}")
    if gpu_id is not None:
        print(f"       CUDA_VISIBLE_DEVICES={gpu_id}")
    print(f"       Log file: {log_file}")
    
    if detach:
        # Ejecutar en background con logs redirigidos a archivo
        try:
            # Abrir archivo de log en modo append para no sobrescribir si ya existe
            log_handle = open(log_file, 'a', buffering=1)  # Line buffering, modo append
            # Escribir separador en el log para indicar nuevo inicio
            log_handle.write(f"\n{'='*60}\n")
            log_handle.write(f"Worker started - GPU {gpu_id if gpu_id is not None else 'CPU'} - PID will be set after start\n")
            log_handle.write(f"Command: {' '.join(cmd)}\n")
            if gpu_id is not None:
                log_handle.write(f"CUDA_VISIBLE_DEVICES={gpu_id}\n")
            log_handle.write(f"{'='*60}\n\n")
            log_handle.flush()
            
            process = subprocess.Popen(
                cmd,
                env=env,
                stdout=log_handle,
                stderr=subprocess.STDOUT,  # Redirigir stderr también a stdout
                start_new_session=True
            )
            
            # Escribir PID en el log
            log_handle.write(f"Worker PID: {process.pid}\n")
            log_handle.flush()
            
            print(f"       Worker started in background (PID: {process.pid})")
            print(f"       Logs will be written to: {log_file}")
            print(f"       View logs with: tail -f {log_file}")
            # No cerrar el handle aquí, se cerrará cuando el proceso termine
            # El handle se mantendrá abierto mientras el proceso esté vivo
            return process
        except Exception as e:
            print(f"[ERROR] Failed to start worker: {e}")
            import traceback
            traceback.print_exc()
            return None
    else:
        # Ejecutar en foreground (bloqueante) - los logs van a stdout
        try:
            subprocess.run(cmd, env=env, check=True)
        except KeyboardInterrupt:
            print(f"\n[INFO] Worker on GPU {gpu_id if gpu_id is not None else 'CPU'} interrupted")
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] Worker on GPU {gpu_id if gpu_id is not None else 'CPU'} failed: {e}")
            return None
        return None


def main():
    """Función principal"""
    parser = argparse.ArgumentParser(
        description='Inicia múltiples workers de Celery, uno por GPU'
    )
    parser.add_argument(
        '--workers',
        type=int,
        help='Número de workers a iniciar (default: número de GPUs disponibles)'
    )
    parser.add_argument(
        '--gpus',
        type=str,
        help='Lista de GPUs a usar, separadas por comas (ej: "0,1,2,3")'
    )
    parser.add_argument(
        '--concurrency',
        type=int,
        default=1,
        help='Concurrencia por worker (default: 1)'
    )
    parser.add_argument(
        '--loglevel',
        type=str,
        default='info',
        choices=['debug', 'info', 'warning', 'error', 'critical'],
        help='Nivel de logging (default: info)'
    )
    parser.add_argument(
        '--detach',
        action='store_true',
        help='Ejecutar workers en background (detached)'
    )
    
    args = parser.parse_args()
    
    # Determinar qué GPUs usar
    if args.gpus:
        # Usar GPUs especificadas
        try:
            gpu_ids = [int(g.strip()) for g in args.gpus.split(',')]
        except ValueError:
            print(f"[ERROR] Invalid GPU list: {args.gpus}")
            print("       Expected format: '0,1,2,3'")
            return 1
    else:
        # Usar todas las GPUs disponibles
        gpu_ids = get_available_gpus()
        if not gpu_ids:
            print("[WARNING] No GPUs detected. Workers will run on CPU.")
            print("[INFO] You can specify GPUs manually with --gpus option")
            # Si no hay GPUs, usar un solo worker en CPU
            gpu_ids = [None] if not args.workers else [None] * args.workers
    
    # Ajustar número de workers
    if args.workers:
        if args.workers > len(gpu_ids):
            print(f"[WARNING] Requested {args.workers} workers but only {len(gpu_ids)} GPUs available")
            print(f"[INFO] Using {len(gpu_ids)} workers (one per GPU)")
        else:
            gpu_ids = gpu_ids[:args.workers]
    
    num_workers = len(gpu_ids)
    
    print("=" * 60)
    print("CELERY MULTI-GPU WORKER STARTER")
    print("=" * 60)
    print()
    print(f"Workers to start: {num_workers}")
    print(f"GPUs to use: {gpu_ids}")
    print(f"Concurrency per worker: {args.concurrency}")
    print(f"Log level: {args.loglevel}")
    print(f"Detached mode: {args.detach}")
    print()
    
    if args.detach:
        print("[INFO] Starting workers in background mode...")
        processes = []
        for gpu_id in gpu_ids:
            if gpu_id is not None:
                process = start_celery_worker(
                    gpu_id,
                    concurrency=args.concurrency,
                    loglevel=args.loglevel,
                    detach=True
                )
                if process:
                    processes.append((gpu_id, process))
                time.sleep(2)  # Pequeña pausa entre workers
            else:
                # CPU worker
                process = start_celery_worker(
                    None,
                    concurrency=args.concurrency,
                    loglevel=args.loglevel,
                    detach=True
                )
                if process:
                    processes.append(('CPU', process))
        
        print()
        print("=" * 60)
        print("WORKERS STARTED")
        print("=" * 60)
        print(f"Started {len(processes)} worker(s) in background:")
        logs_dir = Path(__file__).parent / 'logs'
        for gpu_id, process in processes:
            if gpu_id is not None:
                log_file = logs_dir / f'celery_worker_gpu{gpu_id}.log'
            else:
                log_file = logs_dir / 'celery_worker_cpu.log'
            print(f"  - GPU {gpu_id}: PID {process.pid}, Log: {log_file}")
        print()
        print("Log files location:")
        print(f"  {logs_dir}/")
        print()
        print("To view logs in real-time:")
        for gpu_id, _ in processes:
            if gpu_id is not None:
                print(f"  tail -f logs/celery_worker_gpu{gpu_id}.log  # GPU {gpu_id}")
            else:
                print(f"  tail -f logs/celery_worker_cpu.log  # CPU")
        print()
        print("To stop workers, use:")
        print("  python stop_celery_workers.py")
        print("  or")
        print("  celery -A tasks control shutdown")
        print()
        
        # Guardar PIDs en un archivo para poder detenerlos después
        pid_file = Path(__file__).parent / '.celery_worker_pids.txt'
        with open(pid_file, 'w') as f:
            for gpu_id, process in processes:
                f.write(f"{gpu_id}:{process.pid}\n")
        print(f"Worker PIDs saved to: {pid_file}")
        
    else:
        print("[INFO] Starting workers in foreground mode...")
        print("[INFO] Press Ctrl+C to stop all workers")
        print()
        
        # En modo foreground, solo podemos ejecutar un worker a la vez
        # Para múltiples workers en foreground, necesitaríamos usar multiprocessing
        if num_workers > 1:
            print("[WARNING] Foreground mode with multiple workers not fully supported.")
            print("[INFO] Consider using --detach for multiple workers, or start workers manually:")
            print()
            for gpu_id in gpu_ids:
                if gpu_id is not None:
                    print(f"  Terminal {gpu_id + 1}: CUDA_VISIBLE_DEVICES={gpu_id} celery -A tasks worker --loglevel {args.loglevel} --concurrency {args.concurrency} --hostname=worker-gpu{gpu_id}@%h")
            print()
            response = input("Start single worker in foreground anyway? (y/n): ")
            if response.lower() != 'y':
                return 0
            gpu_id = gpu_ids[0]
        else:
            gpu_id = gpu_ids[0] if gpu_ids else None
        
        start_celery_worker(
            gpu_id,
            concurrency=args.concurrency,
            loglevel=args.loglevel,
            detach=False
        )
    
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n[INFO] Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)




