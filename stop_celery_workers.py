"""
Script para detener todos los workers de Celery que están corriendo.

Este script puede detener workers iniciados de diferentes formas:
- Workers iniciados con celery -A tasks worker
- Workers iniciados con start_celery_workers_multi_gpu.py (detached)
- Workers iniciados manualmente con CUDA_VISIBLE_DEVICES

Uso:
    python stop_celery_workers.py
"""

import sys
import subprocess
import os
import signal
from pathlib import Path

# Agregar el directorio raiz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

def stop_workers_from_pid_file():
    """
    Detiene workers usando el archivo de PIDs guardado por start_celery_workers_multi_gpu.py
    
    Returns:
        Número de workers detenidos
    """
    pid_file = Path(__file__).parent / '.celery_worker_pids.txt'
    
    if not pid_file.exists():
        return 0
    
    stopped_count = 0
    print("[INFO] Deteniendo workers desde archivo de PIDs...")
    
    try:
        with open(pid_file, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or ':' not in line:
                    continue
                
                try:
                    gpu_id, pid = line.split(':', 1)
                    pid = int(pid.strip())
                    
                    # Verificar que el proceso existe y es realmente un worker de Celery
                    try:
                        if sys.platform == 'win32':
                            # Windows: verificar proceso
                            result = subprocess.run(
                                ['tasklist', '/FI', f'PID eq {pid}'],
                                capture_output=True,
                                text=True,
                                timeout=5
                            )
                            if str(pid) in result.stdout:
                                # Verificar que el proceso es realmente un worker de Celery (no vLLM)
                                try:
                                    cmd_result = subprocess.run(
                                        ['wmic', 'process', 'where', f'ProcessId={pid}', 'get', 'CommandLine'],
                                        capture_output=True,
                                        text=True,
                                        timeout=5
                                    )
                                    cmd_line = cmd_result.stdout.lower()
                                    # Verificar que es Celery y no vLLM
                                    is_celery = 'celery' in cmd_line and ('worker' in cmd_line or 'tasks' in cmd_line)
                                    is_vllm = any(kw in cmd_line for kw in ['vllm', 'vllm.engine', 'vllm.worker', 'vllm.serve'])
                                    
                                    if is_vllm:
                                        print(f"  [WARNING] PID {pid} es un proceso de vLLM, NO se detendrá")
                                        continue
                                    elif not is_celery:
                                        print(f"  [WARNING] PID {pid} no parece ser un worker de Celery, NO se detendrá")
                                        continue
                                except Exception as e:
                                    print(f"  [WARNING] No se pudo verificar el proceso {pid}: {e}")
                                    # Continuar con precaución, pero advertir
                                    print(f"  [WARNING] Continuando con la detención, pero verifica que no sea vLLM")
                                
                                # Proceso existe y es Celery, detenerlo
                                subprocess.run(
                                    ['taskkill', '/PID', str(pid), '/F'],
                                    capture_output=True,
                                    timeout=5
                                )
                                print(f"  [OK] Worker GPU {gpu_id} (PID {pid}) detenido")
                                stopped_count += 1
                            else:
                                print(f"  [INFO] Worker GPU {gpu_id} (PID {pid}) ya no existe")
                        else:
                            # Linux/Unix: verificar que es realmente un worker de Celery
                            try:
                                # Leer /proc/<pid>/cmdline para verificar el comando
                                cmdline_file = Path(f'/proc/{pid}/cmdline')
                                if cmdline_file.exists():
                                    with open(cmdline_file, 'r') as f:
                                        cmd_line = f.read().lower()
                                    # Verificar que es Celery y no vLLM
                                    is_celery = 'celery' in cmd_line and ('worker' in cmd_line or 'tasks' in cmd_line)
                                    is_vllm = any(kw in cmd_line for kw in ['vllm', 'vllm.engine', 'vllm.worker', 'vllm.serve'])
                                    
                                    if is_vllm:
                                        print(f"  [WARNING] PID {pid} es un proceso de vLLM, NO se detendrá")
                                        continue
                                    elif not is_celery:
                                        print(f"  [WARNING] PID {pid} no parece ser un worker de Celery, NO se detendrá")
                                        continue
                            except Exception as e:
                                print(f"  [WARNING] No se pudo verificar el proceso {pid}: {e}")
                                # Continuar con precaución, pero advertir
                                print(f"  [WARNING] Continuando con la detención, pero verifica que no sea vLLM")
                            
                            # Proceso existe y es Celery, usar kill
                            os.kill(pid, signal.SIGTERM)
                            print(f"  [OK] Enviado SIGTERM a worker GPU {gpu_id} (PID {pid})")
                            stopped_count += 1
                    except ProcessLookupError:
                        print(f"  [INFO] Worker GPU {gpu_id} (PID {pid}) ya no existe")
                    except PermissionError:
                        print(f"  [WARNING] Sin permisos para detener worker GPU {gpu_id} (PID {pid})")
                    except Exception as e:
                        print(f"  [WARNING] Error al detener worker GPU {gpu_id} (PID {pid}): {e}")
                        
                except ValueError:
                    print(f"  [WARNING] Línea inválida en archivo de PIDs: {line}")
                    continue
        
        # Eliminar archivo de PIDs después de procesarlo
        if stopped_count > 0:
            try:
                pid_file.unlink()
                print(f"[INFO] Archivo de PIDs eliminado")
            except Exception as e:
                print(f"[WARNING] No se pudo eliminar archivo de PIDs: {e}")
        
    except Exception as e:
        print(f"[WARNING] Error al leer archivo de PIDs: {e}")
    
    return stopped_count


def stop_celery_workers():
    """Detiene todos los workers de Celery"""
    print("=" * 70)
    print("DETENER WORKERS DE CELERY")
    print("=" * 70)
    print()
    
    stopped_from_pids = 0
    
    # Metodo 1: Detener workers desde archivo de PIDs (si fueron iniciados con start_celery_workers_multi_gpu.py)
    pid_file = Path(__file__).parent / '.celery_worker_pids.txt'
    if pid_file.exists():
        print("Metodo 1: Deteniendo workers desde archivo de PIDs...")
        stopped_from_pids = stop_workers_from_pid_file()
        print()
    
    # Metodo 2: Usar celery control shutdown
    print("Metodo 2: Enviando comando shutdown a todos los workers...")
    try:
        result = subprocess.run(
            ['celery', '-A', 'tasks', 'control', 'shutdown'],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            print("[OK] Comando shutdown enviado")
            if result.stdout.strip():
                print(result.stdout)
        else:
            print("[INFO] No se encontraron workers activos o ya se detuvieron")
            if result.stderr.strip():
                print(result.stderr)
    except subprocess.CalledProcessError as e:
        print(f"[INFO] No se encontraron workers activos: {e.stderr if e.stderr else str(e)}")
    except FileNotFoundError:
        print("[ERROR] Celery no esta instalado o no esta en el PATH")
        return False
    except Exception as e:
        print(f"[WARNING] Error al enviar shutdown: {e}")
    
    print()
    
    # Esperar un momento para que los workers se detengan
    import time
    if stopped_from_pids > 0:
        print("[INFO] Esperando 3 segundos para que los workers se detengan...")
        time.sleep(3)
        print()
    
    # Metodo 3: Listar workers activos y verificar
    print("Metodo 3: Verificando workers activos...")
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
    
    # Metodo 4: Buscar procesos de celery manualmente (solo si es necesario)
    # IMPORTANTE: Excluir procesos de vLLM para no matarlos accidentalmente
    print()
    print("Metodo 4: Buscando procesos de celery restantes (excluyendo vLLM)...")
    try:
        if sys.platform == 'win32':
            # Windows: buscar procesos celery
            result = subprocess.run(
                ['tasklist', '/FI', 'IMAGENAME eq celery.exe'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if 'celery.exe' in result.stdout:
                print("[INFO] Se encontraron procesos celery.exe")
                print("       Puedes detenerlos manualmente con taskkill")
            
            # Buscar procesos python que sean específicamente workers de Celery
            # IMPORTANTE: Excluir procesos de vLLM
            result2 = subprocess.run(
                ['wmic', 'process', 'where', "name='python.exe'", 'get', 'processid,commandline'],
                capture_output=True,
                text=True,
                timeout=5
            )
            # Filtrar solo procesos que sean workers de Celery, excluyendo vLLM
            celery_keywords = ['celery', '-A', 'tasks', 'worker']
            vllm_keywords = ['vllm', 'vllm.engine', 'vllm.worker', 'vllm.serve']
            
            celery_processes = []
            for line in result2.stdout.split('\n'):
                line_lower = line.lower()
                # Debe contener keywords de Celery
                has_celery_keywords = any(kw in line_lower for kw in celery_keywords)
                # NO debe contener keywords de vLLM
                has_vllm_keywords = any(kw in line_lower for kw in vllm_keywords)
                
                if has_celery_keywords and not has_vllm_keywords and 'worker' in line_lower:
                    celery_processes.append(line)
            
            if celery_processes:
                print("[INFO] Se encontraron procesos de celery/python que podrian ser workers:")
                for proc in celery_processes[:5]:  # Mostrar máximo 5
                    print(f"       {proc.strip()}")
                if len(celery_processes) > 5:
                    print(f"       ... y {len(celery_processes) - 5} más")
                print()
                print("       NOTA: Procesos de vLLM fueron excluidos de esta búsqueda")
                print("       Puedes detenerlos manualmente con taskkill /PID <PID> /F")
        else:
            # Linux/Unix: buscar procesos celery
            result = subprocess.run(
                ['ps', 'aux'],
                capture_output=True,
                text=True,
                timeout=5
            )
            # Filtrar solo procesos que sean workers de Celery, excluyendo vLLM
            celery_keywords = ['celery', '-A', 'tasks', 'worker']
            vllm_keywords = ['vllm', 'vllm.engine', 'vllm.worker', 'vllm.serve']
            
            celery_processes = []
            for line in result.stdout.split('\n'):
                line_lower = line.lower()
                # Debe contener keywords de Celery
                has_celery_keywords = any(kw in line_lower for kw in celery_keywords)
                # NO debe contener keywords de vLLM
                has_vllm_keywords = any(kw in line_lower for kw in vllm_keywords)
                
                if has_celery_keywords and not has_vllm_keywords and 'worker' in line_lower:
                    celery_processes.append(line)
            
            if celery_processes:
                print("[INFO] Se encontraron procesos de celery:")
                for proc in celery_processes[:5]:  # Mostrar máximo 5
                    print(f"       {proc}")
                if len(celery_processes) > 5:
                    print(f"       ... y {len(celery_processes) - 5} más")
                print()
                print("       NOTA: Procesos de vLLM fueron excluidos de esta búsqueda")
                print("       Puedes detenerlos manualmente con: kill <PID>")
            else:
                print("[OK] No se encontraron procesos de celery (vLLM excluido)")
    except Exception as e:
        print(f"[INFO] No se pudieron buscar procesos: {e}")
    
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





