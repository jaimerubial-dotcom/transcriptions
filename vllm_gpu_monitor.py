"""
Módulo para monitorear el uso de GPU cuando se usa vLLM.

IMPORTANTE: vLLM gestiona su propia GPU y modelo. Este módulo solo MONITOREA
el estado de la GPU, no la gestiona directamente. La gestión real de GPU
(de carga de modelo, memoria, etc.) la hace vLLM internamente.
"""

import os
import logging
from typing import Dict, Optional, List, Any

logger = logging.getLogger(__name__)

# Intentar importar pynvml para monitoreo de GPU
try:
    import pynvml
    PYNVML_AVAILABLE = True
    try:
        pynvml.nvmlInit()
        NVML_INITIALIZED = True
    except Exception as e:
        logger.warning(f"Could not initialize NVML: {e}")
        NVML_INITIALIZED = False
except ImportError:
    PYNVML_AVAILABLE = False
    NVML_INITIALIZED = False
    logger.warning("pynvml not available. GPU monitoring will be limited. Install with: pip install nvidia-ml-py3")


def get_gpu_info() -> Optional[List[Dict[str, Any]]]:
    """
    Obtiene información de todas las GPUs disponibles.
    
    Returns:
        Lista de diccionarios con información de cada GPU, o None si no está disponible
    """
    if not PYNVML_AVAILABLE or not NVML_INITIALIZED:
        return None
    
    try:
        device_count = pynvml.nvmlDeviceGetCount()
        gpus = []
        
        for i in range(device_count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            
            # Información básica
            # Algunas versiones de pynvml devuelven bytes, otras strings
            name_raw = pynvml.nvmlDeviceGetName(handle)
            if isinstance(name_raw, bytes):
                name = name_raw.decode('utf-8')
            else:
                name = str(name_raw)
            
            # Memoria
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            total_memory_gb = mem_info.total / (1024**3)
            used_memory_gb = mem_info.used / (1024**3)
            free_memory_gb = mem_info.free / (1024**3)
            memory_used_percent = (mem_info.used / mem_info.total) * 100 if mem_info.total > 0 else 0
            
            # Utilización
            try:
                util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                gpu_util_percent = util.gpu
                memory_util_percent = util.memory
            except:
                gpu_util_percent = None
                memory_util_percent = None
            
            # Temperatura
            try:
                temperature = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            except:
                temperature = None
            
            # Procesos usando la GPU
            processes = []
            try:
                procs = pynvml.nvmlDeviceGetComputeRunningProcesses(handle)
                for proc in procs:
                    try:
                        # Algunas versiones de pynvml devuelven bytes, otras strings
                        proc_name_raw = pynvml.nvmlSystemGetProcessName(proc.pid)
                        if isinstance(proc_name_raw, bytes):
                            proc_name = proc_name_raw.decode('utf-8')
                        else:
                            proc_name = str(proc_name_raw)
                        proc_mem_gb = proc.usedGpuMemory / (1024**3)
                        processes.append({
                            'pid': proc.pid,
                            'name': proc_name,
                            'memory_gb': proc_mem_gb
                        })
                    except:
                        pass
            except:
                pass
            
            gpus.append({
                'index': i,
                'name': name,
                'total_memory_gb': total_memory_gb,
                'used_memory_gb': used_memory_gb,
                'free_memory_gb': free_memory_gb,
                'memory_used_percent': memory_used_percent,
                'gpu_util_percent': gpu_util_percent,
                'memory_util_percent': memory_util_percent,
                'temperature_c': temperature,
                'processes': processes
            })
        
        return gpus
    except Exception as e:
        logger.error(f"Error getting GPU info: {e}")
        return None


def log_gpu_status(logger_instance: Optional[logging.Logger] = None) -> None:
    """
    Registra el estado actual de las GPUs en los logs.
    
    Args:
        logger_instance: Instancia de logger a usar. Si None, usa el logger del módulo.
    """
    log = logger_instance if logger_instance else logger
    
    gpus = get_gpu_info()
    if not gpus:
        log.info("[GPU_MONITOR] GPU monitoring not available (pynvml not installed or NVML not initialized)")
        return
    
    log.info(f"[GPU_MONITOR] GPU Status ({len(gpus)} GPU(s) detected):")
    for gpu in gpus:
        log.info(f"  GPU {gpu['index']}: {gpu['name']}")
        log.info(f"    Memory: {gpu['used_memory_gb']:.2f} GB / {gpu['total_memory_gb']:.2f} GB ({gpu['memory_used_percent']:.1f}% used)")
        log.info(f"    Free: {gpu['free_memory_gb']:.2f} GB")
        if gpu['gpu_util_percent'] is not None:
            log.info(f"    GPU Utilization: {gpu['gpu_util_percent']}%")
        if gpu['memory_util_percent'] is not None:
            log.info(f"    Memory Utilization: {gpu['memory_util_percent']}%")
        if gpu['temperature_c'] is not None:
            log.info(f"    Temperature: {gpu['temperature_c']}°C")
        
        if gpu['processes']:
            log.info(f"    Processes ({len(gpu['processes'])}):")
            for proc in gpu['processes'][:5]:  # Mostrar máximo 5 procesos
                log.info(f"      - PID {proc['pid']}: {proc['name']} ({proc['memory_gb']:.2f} GB)")
            if len(gpu['processes']) > 5:
                log.info(f"      ... and {len(gpu['processes']) - 5} more")


def check_gpu_available(min_free_memory_gb: float = 1.0) -> Dict[str, Any]:
    """
    Verifica si hay GPUs disponibles con suficiente memoria libre.
    
    Args:
        min_free_memory_gb: Memoria libre mínima requerida en GB (default: 1.0 GB)
    
    Returns:
        Dict con:
        - 'available': bool - Si hay GPUs disponibles
        - 'gpus': List[Dict] - Lista de GPUs con suficiente memoria
        - 'total_gpus': int - Total de GPUs detectadas
        - 'message': str - Mensaje descriptivo
    """
    gpus = get_gpu_info()
    
    if not gpus:
        return {
            'available': False,
            'gpus': [],
            'total_gpus': 0,
            'message': 'GPU monitoring not available (pynvml not installed or NVML not initialized)'
        }
    
    available_gpus = [gpu for gpu in gpus if gpu['free_memory_gb'] >= min_free_memory_gb]
    
    if available_gpus:
        return {
            'available': True,
            'gpus': available_gpus,
            'total_gpus': len(gpus),
            'message': f'{len(available_gpus)} GPU(s) available with at least {min_free_memory_gb} GB free memory'
        }
    else:
        return {
            'available': False,
            'gpus': [],
            'total_gpus': len(gpus),
            'message': f'No GPUs available with at least {min_free_memory_gb} GB free memory. Total GPUs: {len(gpus)}'
        }


def format_gpu_summary() -> str:
    """
    Formatea un resumen del estado de las GPUs como texto legible.
    
    Returns:
        String con resumen formateado
    """
    gpus = get_gpu_info()
    if not gpus:
        return "GPU monitoring not available"
    
    lines = [f"GPU Status ({len(gpus)} GPU(s)):"]
    for gpu in gpus:
        lines.append(f"  GPU {gpu['index']}: {gpu['name']}")
        lines.append(f"    Memory: {gpu['used_memory_gb']:.2f} GB / {gpu['total_memory_gb']:.2f} GB ({gpu['memory_used_percent']:.1f}% used)")
        lines.append(f"    Free: {gpu['free_memory_gb']:.2f} GB")
        if gpu['gpu_util_percent'] is not None:
            lines.append(f"    GPU Util: {gpu['gpu_util_percent']}%")
        if gpu['temperature_c'] is not None:
            lines.append(f"    Temp: {gpu['temperature_c']}°C")
    
    return "\n".join(lines)


if __name__ == "__main__":
    # Test del módulo
    print("=== GPU Monitor Test ===")
    print(format_gpu_summary())
    print("\n=== Detailed Info ===")
    log_gpu_status()
    print("\n=== Availability Check ===")
    check_result = check_gpu_available(min_free_memory_gb=1.0)
    print(f"Available: {check_result['available']}")
    print(f"Message: {check_result['message']}")
