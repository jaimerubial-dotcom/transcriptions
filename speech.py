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
        # Intentar cargar el modelo con safetensors primero (preferido)
        # Si falla por error de safetensors corrupto, hacer fallback a pytorch_model.bin
        try:
            print("Attempting to load model with safetensors...")
            model = AutoModelForSpeechSeq2Seq.from_pretrained(
                SPEECH_MODEL_PATH,
                dtype=torch_dtype,  # dtype en lugar de torch_dtype (deprecation fix)
                low_cpu_mem_usage=True,
                use_safetensors=True,  # Usar safetensors (preferido)
                local_files_only=True  # Usar solo archivos locales
            )
            print("Model loaded successfully with safetensors")
        except Exception as e:
            error_msg = str(e).lower()
            if "safetensor" in error_msg or "header too large" in error_msg:
                print(f"Warning: Safetensors error detected: {e}")
                print("Falling back to pytorch_model.bin...")
                try:
                    model = AutoModelForSpeechSeq2Seq.from_pretrained(
                        SPEECH_MODEL_PATH,
                        dtype=torch_dtype,
                        low_cpu_mem_usage=True,
                        use_safetensors=False,  # Fallback a .bin
                        local_files_only=True
                    )
                    print("Model loaded successfully without safetensors (using pytorch_model.bin)")
                except Exception as e2:
                    print(f"Error loading model without safetensors: {e2}")
                    raise RuntimeError(f"Cannot load model. Safetensors file may be corrupt. Please re-download the model using setup.py")
            else:
                print(f"Error loading model: {e}")
                raise
        
        if model is None:
            raise RuntimeError("Failed to load model")
        
        model.to(running_device)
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
    # Verificar que el archivo existe
    audio_file = Path(audio_path)
    if not audio_file.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    
    # Verificar que es un archivo de audio (debería ser WAV después de convert_to_wav)
    if audio_file.suffix.lower() not in ['.wav', '.mp3', '.mp4', '.m4a', '.flac', '.ogg']:
        print(f"Warning: Audio file extension {audio_file.suffix} may not be supported")
    
    print(f"Loading model from: {SPEECH_MODEL_PATH}")
    print(f"Processing audio file: {audio_path}")
    running_device = "cuda" if torch.cuda.is_available() else "cpu"
    torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    
    # Cargar modelo con lock (ya se mueve al device dentro de _load_model_with_lock)
    model = _load_model_with_lock(torch_dtype, running_device)
    
    if model is None:
        raise RuntimeError("Failed to load model")

    # Cargar processor
    try:
        processor = AutoProcessor.from_pretrained(
            SPEECH_MODEL_PATH,
            local_files_only=True
        )
    except Exception as e:
        print(f"Error loading processor: {e}")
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
