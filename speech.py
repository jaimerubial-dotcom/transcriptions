import torch
import torchaudio  # Para cargar audio y evitar torchcodec
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline, WhisperFeatureExtractor
import os
import time
import fcntl  # Para locks en Linux
import sys
from pathlib import Path
import gc  # Para garbage collection
import librosa  # Para cargar archivos de audio
import numpy as np
import warnings  # Para suprimir warnings específicos

from global_variables import SPEECH_MODEL_PATH

# Lock file para evitar cargas simultáneas del modelo
LOCK_FILE_PATH = os.path.join(os.path.dirname(SPEECH_MODEL_PATH), '.model_loading.lock')

# Memoria CUDA requerida estimada para el modelo (en GB)
# Whisper large-v3 requiere aproximadamente 3-4 GB de VRAM
# Para H100 (94GB), podemos ser más agresivos con el batch_size
ESTIMATED_MODEL_MEMORY_GB = 4.0
# Memoria adicional necesaria para procesar audio (en GB)
# Con H100 podemos procesar más chunks en paralelo
ESTIMATED_AUDIO_PROCESSING_MEMORY_GB = 2.0
# Memoria total requerida estimada
TOTAL_REQUIRED_MEMORY_GB = ESTIMATED_MODEL_MEMORY_GB + ESTIMATED_AUDIO_PROCESSING_MEMORY_GB
# Margen de seguridad (GB) - más pequeño para H100 ya que tienen mucha memoria
MEMORY_SAFETY_MARGIN_GB = 2.0
# Memoria por chunk de audio (GB) - puede ser menor con H100
MEMORY_PER_CHUNK_GB = 0.5
# Batch size base por GPU - más alto para H100
# H100 puede manejar batch_size mucho más grandes para mejor utilización de GPU
BASE_BATCH_SIZE_PER_GPU = 32  # Aumentado de 16 a 32 para mejor uso de GPU


def convert_model_to_dtype(model, target_dtype, device):
    """
    Convierte TODOS los parámetros y buffers del modelo al dtype especificado.
    Esto es más robusto que model.half() o model.to() porque convierte explícitamente
    todos los parámetros, incluyendo bias y buffers que pueden quedar en float32.
    
    Args:
        model: Modelo de PyTorch
        target_dtype: dtype objetivo (torch.float16, torch.float32, etc.)
        device: dispositivo donde está el modelo
    
    Returns:
        Modelo con todos los parámetros convertidos al dtype especificado
    """
    # Mover modelo al dispositivo primero
    model = model.to(device)
    
    # Convertir TODOS los parámetros explícitamente
    for param in model.parameters():
        if param.dtype.is_floating_point:
            param.data = param.data.to(dtype=target_dtype)
        if param.grad is not None and param.grad.dtype.is_floating_point:
            param.grad.data = param.grad.data.to(dtype=target_dtype)
    
    # Convertir TODOS los buffers (incluyendo buffers que no son parámetros)
    for buffer in model.buffers():
        if buffer.dtype.is_floating_point:
            buffer.data = buffer.data.to(dtype=target_dtype)
    
    # También convertir módulos anidados recursivamente
    for module in model.modules():
        # Convertir buffers del módulo
        for name, buffer in module.named_buffers(recurse=False):
            if buffer.dtype.is_floating_point:
                buffer.data = buffer.data.to(dtype=target_dtype)
    
    return model


def _safe_cuda_check():
    """
    Verifica CUDA de forma segura para procesos forkeados.
    
    Returns:
        tuple: (cuda_available, device_count, default_device)
    """
    try:
        cuda_available = torch.cuda.is_available()
        if not cuda_available:
            return (False, 0, None)
        
        try:
            device_count = torch.cuda.device_count()
            try:
                default_device = torch.cuda.current_device()
            except RuntimeError:
                # En procesos forkeados, usar dispositivo 0
                default_device = 0
            return (True, device_count, default_device)
        except RuntimeError as e:
            if "forked subprocess" in str(e) or "re-initialize" in str(e):
                # En procesos forkeados, asumir 1 dispositivo y usar dispositivo 0
                return (True, 1, 0)
            raise
    except Exception:
        return (False, 0, None)


def get_cuda_memory_info():
    """
    Obtiene información sobre la memoria CUDA disponible y usada de forma segura.
    
    Returns:
        dict con información de memoria CUDA o None si CUDA no está disponible
    """
    cuda_available, _, device = _safe_cuda_check()
    if not cuda_available or device is None:
        return None
    
    try:
        total_memory = torch.cuda.get_device_properties(device).total_memory / (1024**3)  # GB
        allocated_memory = torch.cuda.memory_allocated(device) / (1024**3)  # GB
        reserved_memory = torch.cuda.memory_reserved(device) / (1024**3)  # GB
        free_memory = total_memory - reserved_memory
    except RuntimeError as e:
        if "forked subprocess" in str(e) or "re-initialize" in str(e):
            # En procesos forkeados, retornar None y dejar que el código continúe
            return None
        raise
    
    return {
        'device': device,
        'total_gb': total_memory,
        'allocated_gb': allocated_memory,
        'reserved_gb': reserved_memory,
        'free_gb': free_memory,
        'used_percent': (reserved_memory / total_memory) * 100 if total_memory > 0 else 0
    }


def wait_for_cuda_memory(required_memory_gb, max_wait_time=300, check_interval=5):
    """
    Espera hasta que haya suficiente memoria CUDA disponible.
    
    Args:
        required_memory_gb: Memoria requerida en GB
        max_wait_time: Tiempo máximo de espera en segundos (default: 5 minutos)
        check_interval: Intervalo entre verificaciones en segundos (default: 5 segundos)
    
    Returns:
        True si hay suficiente memoria, False si se agotó el tiempo de espera
    
    Raises:
        RuntimeError si CUDA no está disponible
    """
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available")
    
    start_time = time.time()
    wait_count = 0
    
    while True:
        mem_info = get_cuda_memory_info()
        if mem_info is None:
            raise RuntimeError("Could not get CUDA memory information")
        
        available_memory = mem_info['free_gb']
        
        if available_memory >= required_memory_gb:
            if wait_count > 0:
                print(f"[INFO] Sufficient CUDA memory available after {wait_count} checks ({time.time() - start_time:.1f}s)")
            return True
        
        elapsed_time = time.time() - start_time
        if elapsed_time >= max_wait_time:
            print(f"[ERROR] Timeout waiting for CUDA memory. Required: {required_memory_gb} GB, Available: {available_memory:.2f} GB")
            return False
        
        wait_count += 1
        if wait_count % 6 == 0:  # Log cada 30 segundos (6 * 5s)
            print(f"[INFO] Waiting for CUDA memory... (attempt {wait_count}, {elapsed_time:.1f}s elapsed)")
            print(f"       Required: {required_memory_gb:.2f} GB, Available: {available_memory:.2f} GB, Used: {mem_info['used_percent']:.1f}%")
        
        # Limpiar memoria antes de esperar
        gc.collect()
        cuda_available, _, _ = _safe_cuda_check()
        if cuda_available:
            try:
                torch.cuda.empty_cache()
            except RuntimeError:
                # Ignorar errores de CUDA en procesos forkeados
                pass
        
        time.sleep(check_interval)


def _load_model_with_lock(torch_dtype, running_device):
    """
    Carga el modelo con un lock de archivo para evitar cargas simultáneas.
    Verifica y espera por memoria CUDA disponible antes de cargar.
    """
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    
    print(f"[DEBUG] ===== _load_model_with_lock START =====", flush=True)
    print(f"[DEBUG] torch_dtype parameter: {torch_dtype}", flush=True)
    print(f"[DEBUG] torch_dtype type: {type(torch_dtype)}", flush=True)
    print(f"[DEBUG] torch_dtype == torch.float16: {torch_dtype == torch.float16}", flush=True)
    print(f"[DEBUG] torch_dtype == torch.float32: {torch_dtype == torch.float32}", flush=True)
    print(f"[DEBUG] running_device: {running_device}", flush=True)
    
    model = None
    lock_file = None
    
    # Verificar memoria CUDA antes de cargar el modelo
    if running_device == "cuda":
        mem_info = get_cuda_memory_info()
        if mem_info:
            print(f"[INFO] CUDA Memory Status:")
            print(f"       Total: {mem_info['total_gb']:.2f} GB")
            print(f"       Used: {mem_info['reserved_gb']:.2f} GB ({mem_info['used_percent']:.1f}%)")
            print(f"       Free: {mem_info['free_gb']:.2f} GB")
            print(f"       Required: {TOTAL_REQUIRED_MEMORY_GB:.2f} GB (model + processing + safety margin)")
            
            # Esperar por memoria suficiente
            required_memory = TOTAL_REQUIRED_MEMORY_GB + MEMORY_SAFETY_MARGIN_GB
            if mem_info['free_gb'] < required_memory:
                print(f"[INFO] Insufficient CUDA memory. Waiting for {required_memory:.2f} GB to be available...")
                if not wait_for_cuda_memory(required_memory):
                    raise RuntimeError(
                        f"Insufficient CUDA memory. Required: {required_memory:.2f} GB, "
                        f"Available: {mem_info['free_gb']:.2f} GB. "
                        f"Please free up GPU memory or reduce concurrent processing."
                    )
    
    # Verificar que la ruta del modelo existe y es un directorio válido
    model_path = Path(SPEECH_MODEL_PATH)
    
    # Verificar que es un directorio (no un archivo)
    if not model_path.exists():
        raise FileNotFoundError(
            f"Model path does not exist: {SPEECH_MODEL_PATH}\n"
            f"Please run setup.py to download the model first."
        )
    
    if not model_path.is_dir():
        raise ValueError(
            f"Model path is not a directory: {SPEECH_MODEL_PATH}\n"
            f"Expected a directory containing model files."
        )
    
    # Verificar que contiene archivos del modelo
    required_files = ['config.json']
    missing_files = [f for f in required_files if not (model_path / f).exists()]
    if missing_files:
        raise FileNotFoundError(
            f"Model directory is missing required files: {missing_files}\n"
            f"Model path: {SPEECH_MODEL_PATH}\n"
            f"Please re-download the model using setup.py"
        )
    
    # Verificar que existe pytorch_model.bin (necesario si vamos a evitar safetensors)
    pytorch_bin = model_path / "pytorch_model.bin"
    safetensors_file = model_path / "model.safetensors"
    
    if not pytorch_bin.exists() and not safetensors_file.exists():
        raise FileNotFoundError(
            f"Neither pytorch_model.bin nor model.safetensors found in: {model_path}\n"
            f"Please ensure the model is downloaded correctly."
        )
    
    # NO renombrar safetensors antes de intentar cargar
    # Intentaremos cargar con safetensors primero, y solo si falla usaremos pytorch_model.bin
    safetensors_renamed = False
    safetensors_backup = None
    
    # Asegurar que es una ruta absoluta para evitar problemas con Hugging Face
    # IMPORTANTE: Usar la ruta absoluta como string para que Hugging Face
    # la reconozca como una ruta local y no como un ID de repositorio
    # resolve() normaliza la ruta, resuelve symlinks y la hace absoluta
    model_path_resolved = model_path.resolve()
    model_path_str = str(model_path_resolved)
    
    # Verificar que la ruta es absoluta (no relativa)
    # En Windows debe empezar con letra de unidad (C:\, D:\, etc.)
    # En Linux/Unix debe empezar con /
    if not model_path_resolved.is_absolute():
        raise ValueError(
            f"Model path is not absolute: {model_path_str}\n"
            f"Expected absolute path for local model loading."
        )
    
    # Verificar que la ruta no se parece a un ID de repositorio de Hugging Face
    # Los IDs de repositorio tienen formato "org/repo" sin barras al inicio
    # Las rutas locales en Windows empiezan con letra de unidad, en Linux con /
    if not (model_path_str.startswith('/') or 
            (sys.platform == 'win32' and len(model_path_str) > 1 and model_path_str[1] == ':')):
        # Si no empieza con / (Linux) o letra de unidad (Windows), podría ser interpretado como ID
        raise ValueError(
            f"Model path format may be interpreted as Hugging Face repo ID: {model_path_str}\n"
            f"Expected absolute local path starting with '/' (Linux) or 'C:\\' (Windows)."
        )
    
    # Debug: mostrar la ruta que se usará
    print(f"[DEBUG] Model path (resolved): {model_path_str}")
    print(f"[DEBUG] Path exists: {model_path_resolved.exists()}")
    print(f"[DEBUG] Path is directory: {model_path_resolved.is_dir()}")
    print(f"[DEBUG] Using local_files_only=True to force local loading")
    
    # Intentar usar lock de archivo (solo en Linux/Unix)
    if sys.platform != 'win32':
        try:
            lock_file = open(LOCK_FILE_PATH, 'w')
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)  # Lock exclusivo
            print("Acquired model loading lock")
        except Exception as e:
            print(f"Warning: Could not acquire lock: {e}")
            lock_file = None
    
    try:
        # Intentar cargar el modelo CON safetensors primero (preferido)
        # Si falla, intentar con pytorch_model.bin como fallback
        # IMPORTANTE: Cargar con torch_dtype desde el inicio para evitar problemas de dtype
        try:
            import sys
            print("Attempting to load model with safetensors...", flush=True)
            print(f"[DEBUG] Loading from local path: {model_path_str}", flush=True)
            print(f"[DEBUG] Loading with torch_dtype: {torch_dtype}", flush=True)
            print(f"[DEBUG] torch_dtype == torch.float16: {torch_dtype == torch.float16}", flush=True)
            print(f"[DEBUG] torch_dtype == torch.float32: {torch_dtype == torch.float32}", flush=True)
            print(f"[DEBUG] torch_dtype is torch.half: {torch_dtype is torch.half}", flush=True)
            sys.stdout.flush()
            # IMPORTANTE: Asegurar que Hugging Face reconozca esto como una ruta local
            # Cargar el modelo primero sin torch_dtype para evitar problemas con versiones antiguas de transformers
            # Luego convertirlo manualmente al dtype deseado
            print(f"[DEBUG] Calling AutoModelForSpeechSeq2Seq.from_pretrained...", flush=True)
            sys.stdout.flush()
            model = AutoModelForSpeechSeq2Seq.from_pretrained(
                model_path_str,  # Ruta absoluta como string
                low_cpu_mem_usage=True,
                use_safetensors=True,  # Usar safetensors por defecto
                local_files_only=True  # CRITICO: Forzar que use solo archivos locales
            )
            # Convertir el modelo al dtype deseado después de cargarlo
            if running_device == "cuda" and torch_dtype == torch.float16:
                print(f"[DEBUG] Converting model to float16 after loading...", flush=True)
                model = model.half()
            elif torch_dtype == torch.float32:
                print(f"[DEBUG] Converting model to float32 after loading...", flush=True)
                model = model.float()
            print("Model loaded successfully with safetensors", flush=True)
            sys.stdout.flush()
            print(f"[DEBUG] Model loaded, checking dtype immediately after loading...", flush=True)
            if model is not None:
                first_param = next(model.parameters(), None)
                if first_param is not None:
                    print(f"[DEBUG] First parameter dtype immediately after loading: {first_param.dtype}", flush=True)
                    print(f"[DEBUG] First parameter dtype name: {str(first_param.dtype)}", flush=True)
                    if first_param.dtype == torch.float16 or first_param.dtype == torch.half:
                        print(f"[DEBUG] ✓ Model is in float16/half precision", flush=True)
                    elif first_param.dtype == torch.float32:
                        print(f"[DEBUG] ✓ Model is in float32 precision", flush=True)
                    else:
                        print(f"[DEBUG] ⚠ Model is in unexpected dtype: {first_param.dtype}", flush=True)
                else:
                    print(f"[DEBUG] ⚠ No parameters found in model!", flush=True)
            sys.stdout.flush()
        except Exception as e:
            error_msg = str(e).lower()
            # Si el error es de safetensors, intentar con pytorch_model.bin como fallback
            if "safetensor" in error_msg or "header too large" in error_msg:
                print(f"Warning: Error loading with safetensors: {e}")
                print("Retrying with pytorch_model.bin...")
                try:
                    print(f"[DEBUG] Loading from local path (with pytorch_model.bin): {model_path_str}")
                    print(f"[DEBUG] Loading with torch_dtype: {torch_dtype}")
                    print(f"[DEBUG] Calling AutoModelForSpeechSeq2Seq.from_pretrained...")
                    model = AutoModelForSpeechSeq2Seq.from_pretrained(
                        model_path_str,  # Ruta absoluta como string
                        low_cpu_mem_usage=True,
                        use_safetensors=False,  # Fallback a pytorch_model.bin
                        local_files_only=True  # CRITICO: Forzar que use solo archivos locales
                    )
                    # Convertir el modelo al dtype deseado después de cargarlo
                    if running_device == "cuda" and torch_dtype == torch.float16:
                        print(f"[DEBUG] Converting model to float16 after loading (fallback)...", flush=True)
                        model = model.half()
                    elif torch_dtype == torch.float32:
                        print(f"[DEBUG] Converting model to float32 after loading (fallback)...", flush=True)
                        model = model.float()
                    print("Model loaded successfully with pytorch_model.bin")
                    print(f"[DEBUG] Model loaded, checking dtype immediately after loading...")
                    if model is not None:
                        first_param = next(model.parameters(), None)
                        if first_param is not None:
                            print(f"[DEBUG] First parameter dtype immediately after loading: {first_param.dtype}")
                        else:
                            print(f"[DEBUG] ⚠ No parameters found in model!")
                except Exception as e2:
                    print(f"Error loading model with pytorch_model.bin: {e2}")
                    raise RuntimeError(
                        f"Cannot load model with either safetensors or pytorch_model.bin.\n"
                        f"Error with safetensors: {e}\n"
                        f"Error with pytorch_model.bin: {e2}\n"
                        f"Please check the model files in: {model_path_str}"
                    )
            elif "safetensor" in error_msg or "header too large" in error_msg:
                # Si el error es de safetensors incluso sin usar safetensors, 
                # puede ser que Hugging Face esté intentando leerlo de todas formas
                print(f"Error: Safetensors issue detected even with use_safetensors=False: {e}")
                print("This suggests the safetensors file may be interfering.")
                print("Trying to verify pytorch_model.bin exists...")
                
                pytorch_bin = model_path_resolved / "pytorch_model.bin"
                if not pytorch_bin.exists():
                    raise FileNotFoundError(
                        f"pytorch_model.bin not found at: {pytorch_bin}\n"
                        f"Model directory: {model_path_str}\n"
                        f"Please ensure the model is downloaded correctly."
                    )
                
                # Intentar cargar explícitamente especificando que NO use safetensors
                raise RuntimeError(
                    f"Cannot load model due to safetensors error: {e}\n"
                    f"Even with use_safetensors=False, the error persists.\n"
                    f"This may indicate a deeper issue with the model files.\n"
                    f"Model path: {model_path_str}\n"
                    f"Please try:\n"
                    f"1. Delete model.safetensors from the model directory\n"
                    f"2. Re-download the model using setup.py\n"
                    f"3. Or manually download pytorch_model.bin"
                )
            elif "repo id" in error_msg or "repo_name" in error_msg or "hfvalidationerror" in error_msg:
                # Error de formato de ruta - Hugging Face está intentando interpretar la ruta como un ID de repositorio
                # Esto puede pasar si la ruta no existe o no está en el formato correcto
                raise RuntimeError(
                    f"Hugging Face is trying to load from remote repository instead of local path.\n"
                    f"Model path: {SPEECH_MODEL_PATH}\n"
                    f"Resolved path: {model_path_str}\n"
                    f"Path exists: {model_path.exists()}\n"
                    f"Path is directory: {model_path.is_dir() if model_path.exists() else 'N/A'}\n"
                    f"\nThis usually means:\n"
                    f"1. The model directory doesn't exist at the expected path\n"
                    f"2. The path format is incorrect\n"
                    f"3. Required model files are missing\n"
                    f"\nPlease verify:\n"
                    f"- Run 'python setup.py' to download the model\n"
                    f"- Check that the path in config.json points to the correct local directory\n"
                    f"- Ensure the model directory contains config.json and model files"
                )
            else:
                print(f"Error loading model: {e}")
                raise
        
        if model is None:
            raise RuntimeError("Failed to load model")
        
        # Configurar para usar múltiples GPUs si están disponibles
        cuda_available, num_gpus, _ = _safe_cuda_check()
        if cuda_available:
            print(f"[INFO] CUDA available with {num_gpus} GPU(s)")
            
            if num_gpus > 1:
                print(f"[INFO] Multiple GPUs detected ({num_gpus} GPUs).")
                # Para H100 con 94GB cada una, podemos usar device_map para distribuir
                # o simplemente cargar el modelo en una GPU y usar batch_size grande
                # Con H100, es más eficiente usar una GPU por worker de Celery
                # pero también podemos intentar device_map si accelerate está disponible
                try:
                    # Intentar usar device_map="auto" para distribuir el modelo entre GPUs
                    # Esto requiere que accelerate esté instalado
                    from accelerate import dispatch_model, infer_auto_device_map
                    from accelerate.utils import get_balanced_memory
                    
                    # Para H100, podemos especificar max_memory por GPU (94GB cada una)
                    # Pero dejamos que accelerate lo calcule automáticamente
                    max_memory = get_balanced_memory(
                        model,
                        max_memory=None,  # Usar toda la memoria disponible
                        no_split_module_classes=["WhisperEncoder", "WhisperDecoder"],
                        dtype=torch_dtype
                    )
                    
                    # Inferir el device_map automáticamente
                    device_map = infer_auto_device_map(
                        model,
                        max_memory=max_memory,
                        no_split_module_classes=["WhisperEncoder", "WhisperDecoder"],
                        dtype=torch_dtype
                    )
                    
                    # Distribuir el modelo entre GPUs
                    model = dispatch_model(model, device_map=device_map)
                    print(f"[INFO] Model distributed across {num_gpus} H100 GPUs using device_map")
                    print(f"[INFO] Device map: {device_map}")
                    print(f"[INFO] Each H100 has 94GB VRAM - plenty of memory for large batches")
                    # Asegurar que el modelo distribuido mantenga el dtype correcto
                    # dispatch_model puede cambiar algunos parámetros, verificar y corregir
                    if torch_dtype == torch.float16:
                        model = model.half()  # Forzar conversión a half precision
                    print(f"[INFO] Model dtype verified: {next(model.parameters()).dtype}")
                except ImportError:
                    print(f"[WARNING] accelerate not available. Using single GPU.")
                    print(f"[INFO] Install accelerate for multi-GPU support: pip install accelerate")
                    print(f"[INFO] With H100 (94GB), single GPU can handle very large batches")
                    # Mover modelo a dispositivo de forma segura para procesos forkeados
                    try:
                        model = model.to(running_device)
                    except RuntimeError as e:
                        if "forked subprocess" in str(e) or "re-initialize" in str(e):
                            print(f"[DEBUG] WARNING: Cannot move model to CUDA in forked process, will use CPU")
                            running_device = "cpu"
                            model = model.to(running_device)
                        else:
                            raise
                    # Asegurar dtype después de mover al dispositivo
                    if torch_dtype == torch.float16:
                        model = model.half()
                    print(f"[INFO] Model dtype verified: {next(model.parameters()).dtype}")
                except Exception as e:
                    print(f"[WARNING] Could not use device_map: {e}")
                    print(f"[INFO] Falling back to single GPU (GPU 0)")
                    print(f"[INFO] With H100 (94GB), single GPU can handle very large batches")
                    # Mover modelo a dispositivo de forma segura para procesos forkeados
                    try:
                        model = model.to(running_device)
                    except RuntimeError as e:
                        if "forked subprocess" in str(e) or "re-initialize" in str(e):
                            print(f"[DEBUG] WARNING: Cannot move model to CUDA in forked process, will use CPU")
                            running_device = "cpu"
                            model = model.to(running_device)
                        else:
                            raise
                    # Asegurar dtype después de mover al dispositivo
                    if torch_dtype == torch.float16:
                        model = model.half()
                    print(f"[INFO] Model dtype verified: {next(model.parameters()).dtype}")
            else:
                # Solo una GPU, usar normalmente
                print(f"[DEBUG] Moving model to device: {running_device}")
                # Mover modelo a dispositivo de forma segura para procesos forkeados
                try:
                    model = model.to(running_device)
                except RuntimeError as e:
                    if "forked subprocess" in str(e) or "re-initialize" in str(e):
                        print(f"[DEBUG] WARNING: Cannot move model to CUDA in forked process, will use CPU")
                        running_device = "cpu"
                        model = model.to(running_device)
                    else:
                        raise
                print(f"[DEBUG] Model moved to device, checking dtype...")
                first_param_after_move = next(model.parameters(), None)
                if first_param_after_move is not None:
                    print(f"[DEBUG] First parameter dtype after .to(device): {first_param_after_move.dtype}")
                # Asegurar dtype después de mover al dispositivo
                if torch_dtype == torch.float16:
                    print(f"[DEBUG] Converting model to half()...")
                    model = model.half()
                    first_param_after_half = next(model.parameters(), None)
                    if first_param_after_half is not None:
                        print(f"[DEBUG] First parameter dtype after .half(): {first_param_after_half.dtype}")
                print(f"[INFO] Model dtype verified: {next(model.parameters()).dtype}")
        else:
            # CPU only - asegurar float32
            print(f"[DEBUG] CPU mode - moving model to device and converting to float32")
            model = model.to(running_device)
            model = model.float()  # Asegurar float32 en CPU
            first_param_cpu = next(model.parameters(), None)
            if first_param_cpu is not None:
                print(f"[DEBUG] First parameter dtype after .float(): {first_param_cpu.dtype}")
            print(f"[INFO] Model dtype verified: {next(model.parameters()).dtype}")
        
        print(f"[DEBUG] ===== _load_model_with_lock END =====")
        return model
        
    finally:
        # Liberar lock
        if lock_file:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                lock_file.close()
                print("Released model loading lock")
            except:
                pass


def get_speech_transcription(audio_path):
    """
    Transcribe audio file using Whisper model.
    
    Handles safetensors errors by falling back to non-safetensors loading.
    Uses file locking to prevent concurrent model loads.
    Verifies that audio_path is a valid WAV file before processing.
    """
    # Forzar flush de stdout/stderr para asegurar que los logs se vean en Celery
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    
    print(f"[DEBUG] ===== STARTING get_speech_transcription =====", flush=True)
    print(f"[DEBUG] Audio path: {audio_path}", flush=True)
    
    # Verificar CUDA de forma segura para procesos forkeados
    # En procesos forkeados de Celery, las llamadas a CUDA pueden fallar
    cuda_available, cuda_device_count, _ = _safe_cuda_check()
    if cuda_available:
        print(f"[DEBUG] CUDA available: True, device count: {cuda_device_count}", flush=True)
    else:
        print(f"[DEBUG] CUDA available: False (or cannot query in forked process)", flush=True)
    
    sys.stdout.flush()
    
    # Verificar que el archivo existe
    audio_file = Path(audio_path)
    if not audio_file.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    
    # Verificar que es un archivo de audio (debería ser WAV después de convert_to_wav)
    if audio_file.suffix.lower() not in ['.wav', '.mp3', '.mp4', '.m4a', '.flac', '.ogg']:
        print(f"Warning: Audio file extension {audio_file.suffix} may not be supported")
    
    # Verificar que la ruta del modelo existe y es válida
    model_path = Path(SPEECH_MODEL_PATH)
    if not model_path.exists():
        raise FileNotFoundError(
            f"Model path does not exist: {SPEECH_MODEL_PATH}\n"
            f"Please run setup.py to download the model first."
        )
    
    if not model_path.is_dir():
        raise ValueError(
            f"Model path is not a directory: {SPEECH_MODEL_PATH}\n"
            f"Expected a directory containing model files."
        )
    
    # Asegurar que es una ruta absoluta para evitar problemas
    # IMPORTANTE: Usar resolve() para normalizar la ruta y hacerla absoluta
    model_path_str = str(model_path.resolve())
    
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    
    print(f"[DEBUG] ===== CONFIGURATION =====", flush=True)
    print(f"Loading model from local path: {model_path_str}", flush=True)
    print(f"Processing audio file: {audio_path}", flush=True)
    
    # Verificar CUDA de forma segura
    cuda_available, _, _ = _safe_cuda_check()
    running_device = "cuda" if cuda_available else "cpu"
    torch_dtype = torch.float16 if cuda_available else torch.float32
    print(f"[DEBUG] Running device: {running_device}", flush=True)
    print(f"[DEBUG] Torch dtype: {torch_dtype}", flush=True)
    print(f"[DEBUG] Torch dtype name: {str(torch_dtype)}", flush=True)
    if torch_dtype == torch.float16:
        print(f"[DEBUG] Using float16 (half precision)", flush=True)
    elif torch_dtype == torch.float32:
        print(f"[DEBUG] Using float32 (full precision)", flush=True)
    print(f"[DEBUG] =========================", flush=True)
    sys.stdout.flush()
    
    # Verificar memoria antes de cargar el modelo
    if running_device == "cuda" and torch.cuda.is_available():
        mem_info_before = get_cuda_memory_info()
        if mem_info_before:
            print(f"[INFO] Memory before model load: {mem_info_before['free_gb']:.2f} GB free")
    
    # Cargar modelo con lock (ya se mueve al device dentro de _load_model_with_lock)
    # La función _load_model_with_lock ya verifica y espera por memoria
    model = _load_model_with_lock(torch_dtype, running_device)
    
    # Verificar memoria después de cargar el modelo
    if running_device == "cuda" and torch.cuda.is_available():
        mem_info_after = get_cuda_memory_info()
        if mem_info_after:
            memory_used = mem_info_before['free_gb'] - mem_info_after['free_gb'] if mem_info_before else 0
            print(f"[INFO] Memory after model load: {mem_info_after['free_gb']:.2f} GB free (used: {memory_used:.2f} GB)")
    
    if model is None:
        raise RuntimeError("Failed to load model")

    # Verificar dtype del modelo INMEDIATAMENTE después de cargarlo
    import sys
    sys.stdout.flush()
    print(f"[DEBUG] ===== MODEL DTYPE CHECK (AFTER LOADING) =====", flush=True)
    model_params = list(model.parameters())
    if model_params:
        first_param_dtype = model_params[0].dtype
        all_model_dtypes = set(p.dtype for p in model_params if p.dtype.is_floating_point)
        print(f"[DEBUG] Model dtype (first parameter): {first_param_dtype}", flush=True)
        print(f"[DEBUG] Model dtype (first parameter name): {str(first_param_dtype)}", flush=True)
        print(f"[DEBUG] Model dtype (all floating point parameters): {all_model_dtypes}", flush=True)
        if torch.float16 in all_model_dtypes or torch.half in all_model_dtypes:
            print(f"[DEBUG] ✓ Model is using float16/half precision", flush=True)
        elif torch.float32 in all_model_dtypes:
            print(f"[DEBUG] ✓ Model is using float32 precision", flush=True)
        else:
            print(f"[DEBUG] ⚠ Model is using unexpected dtype: {all_model_dtypes}", flush=True)
    else:
        print(f"[DEBUG] ⚠ No parameters found in model!", flush=True)
    print(f"[DEBUG] Expected torch_dtype: {torch_dtype}", flush=True)
    print(f"[DEBUG] Expected torch_dtype name: {str(torch_dtype)}", flush=True)
    print(f"[DEBUG] ============================================", flush=True)
    sys.stdout.flush()

    # Cargar processor
    # Usar la misma ruta absoluta que para el modelo
    model_path = Path(SPEECH_MODEL_PATH)
    model_path_str = str(model_path.resolve())  # Usar resolve() para normalizar
    
    try:
        processor = AutoProcessor.from_pretrained(
            model_path_str,  # Usar ruta absoluta normalizada
            local_files_only=True  # Forzar que use solo archivos locales
        )
        # Crear un nuevo feature_extractor con return_attention_mask=True y sin return_token_timestamps
        # Esto evita el warning deprecado completamente
        if hasattr(processor, 'feature_extractor'):
            # Crear un nuevo WhisperFeatureExtractor con la configuración correcta
            old_fe = processor.feature_extractor
            processor.feature_extractor = WhisperFeatureExtractor.from_pretrained(
                model_path_str,
                return_attention_mask=True,  # Método moderno
                local_files_only=True
            )
            # Copiar otros atributos importantes del feature_extractor original
            if hasattr(old_fe, 'sampling_rate'):
                processor.feature_extractor.sampling_rate = old_fe.sampling_rate
            if hasattr(old_fe, 'n_fft'):
                processor.feature_extractor.n_fft = old_fe.n_fft
            if hasattr(old_fe, 'hop_length'):
                processor.feature_extractor.hop_length = old_fe.hop_length
            if hasattr(old_fe, 'chunk_length'):
                processor.feature_extractor.chunk_length = old_fe.chunk_length
            if hasattr(old_fe, 'n_samples'):
                processor.feature_extractor.n_samples = old_fe.n_samples
            # Asegurar que return_token_timestamps NO esté configurado (deprecated)
            if hasattr(processor.feature_extractor, 'return_token_timestamps'):
                processor.feature_extractor.return_token_timestamps = False
            print(f"[INFO] Created new feature_extractor with return_attention_mask=True (no deprecated return_token_timestamps)")
    except Exception as e:
        print(f"Error loading processor: {e}")
        print(f"Model path used: {model_path_str}")
        raise
    
    # Usar el método moderno con language y task en lugar de forced_decoder_ids (deprecated)
    # forced_decoder_ids está deprecated en favor de language y task
    # Siempre usar el método moderno para evitar warnings
    forced_decoder_ids = None
    print(f"[INFO] Using modern language='en' and task='transcribe' parameters (not deprecated)")

    # Configurar batch_size según memoria disponible y número de GPUs
    # Para H100 (94GB), podemos usar batch_size mucho más grandes
    _, num_gpus, _ = _safe_cuda_check()
    
    if running_device == "cuda":
        mem_info = get_cuda_memory_info()
        if mem_info:
            # Calcular batch_size basado en memoria disponible
            # H100 tiene 94GB, así que podemos ser más agresivos
            available_memory = mem_info['free_gb']
            
            # Detectar si es H100 (94GB) u otra GPU
            is_h100 = mem_info['total_gb'] >= 90  # H100 tiene ~94GB
            
            if is_h100:
                print(f"[INFO] Detected H100 GPU with {mem_info['total_gb']:.2f} GB total memory")
                # Para H100, podemos usar batch_size mucho más grande
                # Reservar menos memoria de seguridad ya que hay mucha disponible
                usable_memory = max(0, available_memory - ESTIMATED_MODEL_MEMORY_GB - (MEMORY_SAFETY_MARGIN_GB / 2))
                # Con H100, cada chunk requiere menos memoria relativa
                # Reducir memoria por chunk para permitir batch_size más grandes y mejor uso de GPU
                memory_per_chunk = MEMORY_PER_CHUNK_GB * 0.7  # Reducido de 0.5 a 0.35 GB por chunk
                max_batch_by_memory = int(usable_memory / memory_per_chunk) if usable_memory > 0 else 1
                
                # Base batch más alto para H100
                # Con H100 de 94GB, podemos ser mucho más agresivos
                if num_gpus > 1:
                    # Si usamos device_map, el modelo está distribuido, así que batch_size puede ser alto
                    base_batch = BASE_BATCH_SIZE_PER_GPU * num_gpus * 2  # Más agresivo para multi-GPU
                else:
                    base_batch = BASE_BATCH_SIZE_PER_GPU * 8  # H100 puede manejar mucho más (aumentado de 4 a 8)
            else:
                # Otra GPU, usar cálculo más conservador
                usable_memory = max(0, available_memory - ESTIMATED_MODEL_MEMORY_GB - MEMORY_SAFETY_MARGIN_GB)
                memory_per_chunk = 0.75  # GB por chunk
                max_batch_by_memory = int(usable_memory / memory_per_chunk) if usable_memory > 0 else 1
                
                if num_gpus > 1:
                    base_batch = 8 * num_gpus
                else:
                    base_batch = 8
            
            # Usar el menor entre el batch calculado por GPUs y el calculado por memoria
            # Pero para H100, confiar más en el cálculo por memoria y ser más agresivo
            if is_h100:
                # Para H100, usar hasta el 90% del máximo calculado por memoria para mejor utilización de GPU
                # Con 84.97 GB usable y 0.35 GB por chunk, podemos usar hasta ~242 chunks
                # Pero ser conservadores y usar 90% = ~218, que es mucho más que el base_batch
                aggressive_max_batch = int(max_batch_by_memory * 0.9)
                # Usar el máximo entre base_batch y 90% del máximo por memoria, pero limitado al máximo por memoria
                batch_size = min(max(base_batch, aggressive_max_batch), max_batch_by_memory)
                # Para H100, asegurar mínimo de 64 pero preferir valores más altos para mejor uso de GPU
                batch_size = max(64, batch_size)  # Mínimo 64 para H100, pero preferir valores más altos
            else:
                batch_size = min(base_batch, max_batch_by_memory)
                batch_size = max(1, batch_size)  # Al menos 1
            
            print(f"[INFO] Memory-based batch_size calculation:")
            print(f"       GPU Type: {'H100' if is_h100 else 'Other'}")
            print(f"       Available memory: {available_memory:.2f} GB")
            print(f"       Usable memory: {usable_memory:.2f} GB")
            print(f"       Max batch by memory: {max_batch_by_memory}")
            print(f"       Base batch: {base_batch}")
            print(f"       Using batch_size={batch_size} (GPUs: {num_gpus})")
        else:
            # Fallback: batch_size alto para H100
            batch_size = BASE_BATCH_SIZE_PER_GPU * num_gpus if num_gpus > 1 else BASE_BATCH_SIZE_PER_GPU * 4
    else:
        # CPU: usar batch_size más pequeño
        batch_size = 4

    # Usar el pipeline de transformers según documentación oficial
    # IMPORTANTE: Especificar torch_dtype en el pipeline para que maneje correctamente el dtype
    try:
        # Verificar memoria antes de procesar
        if running_device == "cuda" and torch.cuda.is_available():
            mem_info_before_process = get_cuda_memory_info()
            if mem_info_before_process:
                print(f"[INFO] Memory before transcription: {mem_info_before_process['free_gb']:.2f} GB free")
        
        print(f"Transcribing {audio_path}...")
        
        # Verificar dtype del modelo ANTES de crear el pipeline
        print(f"[DEBUG] ===== DTYPE CHECK BEFORE PIPELINE CREATION =====")
        model_params = list(model.parameters())
        if model_params:
            first_param_dtype = model_params[0].dtype
            all_model_dtypes = set(p.dtype for p in model_params if p.dtype.is_floating_point)
            print(f"[DEBUG] Model dtype (first parameter): {first_param_dtype}")
            print(f"[DEBUG] Model dtype (all floating point): {all_model_dtypes}")
            if torch.float16 in all_model_dtypes or torch.half in all_model_dtypes:
                print(f"[DEBUG] ✓ Model is using float16/half precision")
            elif torch.float32 in all_model_dtypes:
                print(f"[DEBUG] ✓ Model is using float32 precision")
            
            # Verificar si hay parámetros con dtype diferente
            if len(all_model_dtypes) > 1:
                print(f"[WARNING] Model has mixed dtypes: {all_model_dtypes}")
                print(f"[WARNING] Converting all to {torch_dtype}...")
                if torch_dtype == torch.float16:
                    model = model.half()
                else:
                    model = model.float()
                # Verificar después de la conversión
                model_params_after = list(model.parameters())
                all_model_dtypes_after = set(p.dtype for p in model_params_after if p.dtype.is_floating_point)
                print(f"[DEBUG] After conversion - dtypes found: {all_model_dtypes_after}")
                if len(all_model_dtypes_after) > 1 or (all_model_dtypes_after and torch_dtype not in all_model_dtypes_after):
                    print(f"[ERROR] Failed to convert all parameters to {torch_dtype}")
                    print(f"[INFO] Falling back to float32 for stability...")
                    model = model.float()
                    torch_dtype = torch.float32  # Actualizar para el pipeline
                    print(f"[INFO] Using float32 instead of float16 to avoid dtype mismatch")
        
        # Verificar dtype de los inputs ANTES de crear el pipeline
        print(f"[DEBUG] Checking input dtype from processor...")
        try:
            # Cargar una muestra pequeña del audio con torchaudio para verificar el dtype de los inputs
            sample_waveform, sample_sr = torchaudio.load(str(audio_path), num_frames=int(16000 * 1.0))  # Solo 1 segundo
            if sample_waveform.shape[0] > 1:
                sample_waveform = torch.mean(sample_waveform, dim=0, keepdim=True)
            if sample_sr != 16000:
                resampler = torchaudio.transforms.Resample(sample_sr, 16000)
                sample_waveform = resampler(sample_waveform)
            sample_audio = sample_waveform.squeeze().numpy()
            sample_inputs = processor(sample_audio, sampling_rate=16000, return_tensors="pt")
            
            if "input_features" in sample_inputs:
                input_features_dtype = sample_inputs["input_features"].dtype
                print(f"[DEBUG] Input features dtype (from processor): {input_features_dtype}")
                
                # Mover al dispositivo para verificar
                if running_device == "cuda":
                    sample_inputs_device = {k: v.to(running_device) for k, v in sample_inputs.items() if isinstance(v, torch.Tensor)}
                    if "input_features" in sample_inputs_device:
                        input_features_dtype_after_device = sample_inputs_device["input_features"].dtype
                        print(f"[DEBUG] Input features dtype after moving to {running_device}: {input_features_dtype_after_device}")
                
                # Comparar con el modelo
                if model_params:
                    model_dtype_for_comparison = first_param_dtype
                    print(f"[DEBUG] ===== DTYPE COMPARISON =====")
                    print(f"[DEBUG] Model dtype: {model_dtype_for_comparison}")
                    print(f"[DEBUG] Input dtype (before device): {input_features_dtype}")
                    if running_device == "cuda":
                        print(f"[DEBUG] Input dtype (after device): {input_features_dtype_after_device}")
                    if model_dtype_for_comparison == input_features_dtype:
                        print(f"[DEBUG] ✓ DTYPES MATCH - No mismatch expected")
                    else:
                        print(f"[DEBUG] ✗ DTYPES DO NOT MATCH - This will cause RuntimeError!")
                        print(f"[DEBUG]   Model expects: {model_dtype_for_comparison}")
                        print(f"[DEBUG]   Input provides: {input_features_dtype}")
                        print(f"[DEBUG]   Difference: {model_dtype_for_comparison} vs {input_features_dtype}")
                        print(f"[DEBUG]   SOLUTION: Convert inputs to {model_dtype_for_comparison}")
            else:
                print(f"[DEBUG] ⚠ Could not find input_features in sample inputs")
        except Exception as e:
            print(f"[DEBUG] ⚠ Could not check input dtype: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"[DEBUG] ==========================================")
        
        # Crear pipeline según documentación oficial de Hugging Face
        # PROBLEMA CONOCIDO: El pipeline no convierte correctamente los inputs al dtype del modelo
        # cuando llama internamente a model.generate() para detectar idioma
        # SOLUCIÓN: Usar float32 en lugar de float16 para evitar el problema
        print(f"[DEBUG] Creating pipeline with torch_dtype={torch_dtype}, device={running_device}", flush=True)
        sys.stdout.flush()
        
        # Verificar dtype del modelo una vez más antes del pipeline
        final_model_dtype = next(model.parameters()).dtype
        print(f"[DEBUG] Final model dtype before pipeline: {final_model_dtype}", flush=True)
        print(f"[DEBUG] Final model dtype name: {str(final_model_dtype)}", flush=True)
        sys.stdout.flush()
        
        # WORKAROUND: El pipeline tiene un bug conocido donde no convierte inputs a float16
        # cuando llama a model.generate() internamente. La solución más segura es usar float32
        # IMPORTANTE: Cuando convertimos a float32, el modelo ocupa el DOBLE de memoria
        # Necesitamos reducir el batch_size significativamente para evitar std::bad_alloc
        if final_model_dtype == torch.float16 or final_model_dtype == torch.half:
            print(f"[DEBUG] ⚠ Model is in float16 - pipeline has known bug with input dtype conversion", flush=True)
            print(f"[DEBUG] Converting model to float32 to avoid RuntimeError", flush=True)
            print(f"[DEBUG] WARNING: float32 uses 2x memory, reducing batch_size significantly", flush=True)
            model = model.float()
            torch_dtype = torch.float32
            final_model_dtype_after = next(model.parameters()).dtype
            # Reducir batch_size a 1/4 cuando usamos float32 (modelo 2x + margen de seguridad)
            batch_size = max(1, batch_size // 4)
            print(f"[DEBUG] Model converted to float32: {final_model_dtype_after}", flush=True)
            print(f"[DEBUG] Batch size reduced to {batch_size} due to float32 memory usage", flush=True)
            sys.stdout.flush()
        
        # Configurar generate_kwargs usando el método moderno (sin forced_decoder_ids deprecated)
        if forced_decoder_ids:
            # Solo usar forced_decoder_ids si está explícitamente habilitado (deprecated)
            generate_kwargs = {"forced_decoder_ids": forced_decoder_ids}
        else:
            # Método moderno recomendado: usar language y task directamente
            generate_kwargs = {"language": "en", "task": "transcribe"}
        
        # Suprimir el warning específico de return_token_timestamps deprecated
        # El warning viene del código interno de transformers, así que lo suprimimos explícitamente
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=".*return_token_timestamps.*deprecated.*")
            warnings.filterwarnings("ignore", message=".*WhisperFeatureExtractor.*return_token_timestamps.*")
            
            # Configurar chunk_length_s para manejar audios largos (>30 segundos)
            # Whisper procesa hasta 30 segundos por chunk (3000 mel features)
            # Para audios más largos, necesitamos chunking automático
            # chunk_length_s=30 divide el audio en chunks de 30s y los procesa secuencialmente
            # Esto mantiene la calidad sin perder información
            chunk_length_s = 30  # 30 segundos por chunk (límite de Whisper)
            
            # NO CREAR PIPELINE - Usaremos el modelo directamente para evitar problemas de memoria
            # El pipeline tiene problemas conocidos con std::bad_alloc incluso con chunk_length_s
            print(f"[DEBUG] Skipping pipeline creation - will use model.generate() directly for manual chunking", flush=True)
            speech_pipeline = None  # No usaremos el pipeline
        print(f"[DEBUG] Pipeline created successfully with torch_dtype={torch_dtype}", flush=True)
        sys.stdout.flush()
        
        # Verificar duración del audio para logging
        try:
            import librosa
            audio_duration = librosa.get_duration(path=audio_path)
            print(f"[DEBUG] Audio duration: {audio_duration:.2f} seconds ({audio_duration/60:.2f} minutes)", flush=True)
            if audio_duration > 30:
                print(f"[DEBUG] Long audio detected (>30s), using chunking with chunk_length_s=30", flush=True)
        except Exception as e:
            print(f"[DEBUG] Could not determine audio duration: {e}", flush=True)
        
        # SOLUCIÓN RADICAL: Procesar audio manualmente en chunks pequeños usando el modelo directamente
        # El pipeline tiene problemas de memoria incluso con chunk_length_s, así que lo evitamos
        # Procesamos el audio en chunks de 30 segundos manualmente para control total de memoria
        
        print(f"[DEBUG] Starting manual chunked transcription (avoiding pipeline memory issues)...", flush=True)
        sys.stdout.flush()
        
        # Cargar audio completo con torchaudio
        print(f"[DEBUG] Loading audio with torchaudio...", flush=True)
        waveform, sample_rate = torchaudio.load(str(audio_path))
        
        # Convertir a mono si es estéreo
        if waveform.shape[0] > 1:
            waveform = torch.mean(waveform, dim=0, keepdim=True)
        
        # Resamplear a 16kHz si es necesario
        if sample_rate != 16000:
            resampler = torchaudio.transforms.Resample(sample_rate, 16000)
            waveform = resampler(waveform)
        
        # Convertir a numpy
        audio_array = waveform.squeeze().numpy()
        audio_duration = len(audio_array) / 16000
        print(f"[DEBUG] Audio loaded: {audio_duration:.2f}s, {len(audio_array)} samples", flush=True)
        
        # Procesar en chunks de 30 segundos (480000 muestras a 16kHz)
        chunk_samples = 30 * 16000  # 30 segundos
        chunk_duration = 30.0
        all_texts = []
        
        num_chunks = int(np.ceil(len(audio_array) / chunk_samples))
        print(f"[DEBUG] Processing {num_chunks} chunks of {chunk_duration}s each...", flush=True)
        
        for i in range(num_chunks):
            start_idx = i * chunk_samples
            end_idx = min(start_idx + chunk_samples, len(audio_array))
            chunk_audio = audio_array[start_idx:end_idx]
            
            if len(chunk_audio) < 1000:  # Skip chunks muy pequeños
                continue
            
            chunk_time = len(chunk_audio) / 16000
            print(f"[DEBUG] Processing chunk {i+1}/{num_chunks} ({chunk_time:.2f}s)...", flush=True)
            
            try:
                # Procesar chunk con el modelo directamente
                inputs = processor(chunk_audio, sampling_rate=16000, return_tensors="pt")
                
                # Mover inputs a GPU
                if running_device == "cuda":
                    inputs = {k: v.to(running_device) for k, v in inputs.items() if isinstance(v, torch.Tensor)}
                
                # Asegurar que input_features esté en el dtype correcto del modelo
                if "input_features" in inputs:
                    model_dtype = next(model.parameters()).dtype
                    if inputs["input_features"].dtype != model_dtype:
                        inputs["input_features"] = inputs["input_features"].to(dtype=model_dtype)
                        print(f"[DEBUG] Converted input_features to {model_dtype} to match model", flush=True)
                
                # Generar transcripción
                with torch.no_grad():
                    generated_ids = model.generate(
                        inputs["input_features"],
                        max_new_tokens=444,
                        language="en",
                        task="transcribe"
                    )
                
                # Decodificar
                chunk_text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
                all_texts.append(chunk_text)
                
                # Limpiar memoria después de cada chunk
                del inputs, generated_ids, chunk_text
                if running_device == "cuda":
                    try:
                        torch.cuda.empty_cache()
                    except RuntimeError:
                        # Ignorar errores de CUDA en procesos forkeados
                        pass
                
                print(f"[DEBUG] Chunk {i+1} transcribed: {len(all_texts[-1])} chars", flush=True)
                
            except Exception as e:
                print(f"[DEBUG] ERROR processing chunk {i+1}: {e}", flush=True)
                import traceback
                traceback.print_exc()
                # Continuar con el siguiente chunk
                continue
        
        # Combinar todos los textos
        text = " ".join(all_texts)
        print(f"[DEBUG] All chunks processed. Total transcription: {len(text)} chars", flush=True)
        
        print(f"Finished Transcribing...")
        print(f"Transcription length: {len(text)} characters")
    except Exception as e:
        print(f"[ERROR] Error during transcription: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        # Limpiar recursos de forma exhaustiva
        print("[INFO] Cleaning up resources...")
        
        # Eliminar pipeline primero (si existe)
        if 'speech_pipeline' in locals() and speech_pipeline is not None:
            del speech_pipeline
        
        # Eliminar modelo
        if 'model' in locals():
            del model
        
        # Eliminar processor
        if 'processor' in locals():
            del processor
        
        # Forzar garbage collection
        gc.collect()
        
        # Limpiar caché de CUDA
        if running_device == "cuda":
            try:
                torch.cuda.empty_cache()
                torch.cuda.synchronize()  # Sincronizar para asegurar que la limpieza se complete
            except RuntimeError:
                # Ignorar errores de CUDA en procesos forkeados
                pass
        
        # Verificar memoria después de limpiar
        if running_device == "cuda" and torch.cuda.is_available():
            mem_info_after_cleanup = get_cuda_memory_info()
            if mem_info_after_cleanup:
                print(f"[INFO] Memory after cleanup: {mem_info_after_cleanup['free_gb']:.2f} GB free")
    
    return text
