import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline
import os
import time
import fcntl  # Para locks en Linux
import sys
from pathlib import Path

from global_variables import SPEECH_MODEL_PATH

# Lock file para evitar cargas simultáneas del modelo
LOCK_FILE_PATH = os.path.join(os.path.dirname(SPEECH_MODEL_PATH), '.model_loading.lock')


def _load_model_with_lock(torch_dtype, running_device):
    """
    Carga el modelo con un lock de archivo para evitar cargas simultáneas.
    """
    model = None
    lock_file = None
    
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
    
    # Si existe safetensors pero tiene problemas, renombrarlo temporalmente
    safetensors_renamed = False
    safetensors_backup = None
    if safetensors_file.exists() and pytorch_bin.exists():
        # Si tenemos ambos, renombrar safetensors temporalmente para forzar uso de .bin
        try:
            safetensors_backup = model_path / "model.safetensors.temp_disabled"
            if not safetensors_backup.exists():
                safetensors_file.rename(safetensors_backup)
                safetensors_renamed = True
                print(f"[INFO] Temporarily renamed model.safetensors to force use of pytorch_model.bin")
        except Exception as rename_error:
            print(f"[WARNING] Could not rename safetensors file: {rename_error}")
            safetensors_renamed = False
    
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
        # Intentar cargar el modelo SIN safetensors primero (más compatible)
        # Si el archivo safetensors tiene problemas, esto evita el error "header too large"
        # Solo intentar con safetensors si falla sin safetensors y el error no es de safetensors
        try:
            print("Attempting to load model without safetensors (using pytorch_model.bin)...")
            print(f"[DEBUG] Loading from local path: {model_path_str}")
            # IMPORTANTE: Asegurar que Hugging Face reconozca esto como una ruta local
            # Usar use_safetensors=False para evitar problemas con archivos safetensors corruptos
            model = AutoModelForSpeechSeq2Seq.from_pretrained(
                model_path_str,  # Ruta absoluta como string
                dtype=torch_dtype,  # dtype en lugar de torch_dtype (deprecation fix)
                low_cpu_mem_usage=True,
                use_safetensors=False,  # NO usar safetensors para evitar "header too large"
                local_files_only=True  # CRITICO: Forzar que use solo archivos locales
            )
            print("Model loaded successfully without safetensors (using pytorch_model.bin)")
        except Exception as e:
            error_msg = str(e).lower()
            # Si el error NO es de safetensors, intentar con safetensors como fallback
            if "safetensor" not in error_msg and "header too large" not in error_msg:
                print(f"Warning: Error loading without safetensors: {e}")
                print("Retrying with safetensors...")
                try:
                    print(f"[DEBUG] Loading from local path (with safetensors): {model_path_str}")
                    model = AutoModelForSpeechSeq2Seq.from_pretrained(
                        model_path_str,  # Ruta absoluta como string
                        dtype=torch_dtype,
                        low_cpu_mem_usage=True,
                        use_safetensors=True,  # Intentar con safetensors
                        local_files_only=True  # CRITICO: Forzar que use solo archivos locales
                    )
                    print("Model loaded successfully with safetensors")
                except Exception as e2:
                    print(f"Error loading model with safetensors: {e2}")
                    raise RuntimeError(
                        f"Cannot load model with either safetensors or pytorch_model.bin.\n"
                        f"Error without safetensors: {e}\n"
                        f"Error with safetensors: {e2}\n"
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
        
        model.to(running_device)
        return model
        
    finally:
        # Restaurar safetensors si fue renombrado
        if safetensors_renamed and safetensors_backup and safetensors_backup.exists():
            try:
                safetensors_backup.rename(safetensors_file)
                print(f"[INFO] Restored model.safetensors file")
            except Exception as restore_error:
                print(f"[WARNING] Could not restore safetensors file: {restore_error}")
        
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
    
    print(f"Loading model from local path: {model_path_str}")
    print(f"Processing audio file: {audio_path}")
    running_device = "cuda" if torch.cuda.is_available() else "cpu"
    torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    
    # Cargar modelo con lock (ya se mueve al device dentro de _load_model_with_lock)
    model = _load_model_with_lock(torch_dtype, running_device)
    
    if model is None:
        raise RuntimeError("Failed to load model")

    # Cargar processor
    # Usar la misma ruta absoluta que para el modelo
    model_path = Path(SPEECH_MODEL_PATH)
    model_path_str = str(model_path.resolve())  # Usar resolve() para normalizar
    
    try:
        processor = AutoProcessor.from_pretrained(
            model_path_str,  # Usar ruta absoluta normalizada
            local_files_only=True  # Forzar que use solo archivos locales
        )
    except Exception as e:
        print(f"Error loading processor: {e}")
        print(f"Model path used: {model_path_str}")
        raise

    # Crear pipeline
    speech_pipeline = pipeline(
        "automatic-speech-recognition",
        model=model,
        tokenizer=processor.tokenizer,
        feature_extractor=processor.feature_extractor,
        max_new_tokens=128,
        chunk_length_s=20,
        batch_size=8,
        dtype=torch_dtype,  # dtype en lugar de torch_dtype (deprecation fix)
        device=running_device,
    )
    
    try:
        print(f"Transcribing {audio_path}...")
        result = speech_pipeline(audio_path, return_timestamps=False)
        print(f"Finished Transcribing...")
        print(f"Result: {result}")
        
        text = result['text']
    finally:
        # Limpiar recursos
        del speech_pipeline
        del model
        del processor
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    
    return text
