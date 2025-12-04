"""
Variables globales - DEPRECADO
Este archivo se mantiene solo para compatibilidad con código existente.
Se recomienda usar config.py y get_config() para obtener todas las configuraciones.
"""

import os
from pathlib import Path

# Importar configuración central
try:
    import sys
    root_dir = Path(__file__).parent
    if str(root_dir) not in sys.path:
        sys.path.insert(0, str(root_dir))
    from config import get_config
    _config = get_config()
    
    # Mapear a variables globales para compatibilidad
    ROOT_DIRECTORY = str(_config.root_directory)
    BASE_MODEL_DIRECTORY = str(_config.models_directory)
    BASE_DATA_DIRECTORY = str(_config.data_directory)
    BASE_DATA_UPLOADED_RECORDINGS_DIRECTORY = str(_config.uploaded_recordings_directory)
    BASE_DATA_CONVERTED_RECORDINGS_DIRECTORY = str(_config.converted_recordings_directory)
    BASE_DATABASE_DIRECTORY = str(_config.database_directory)
    BASE_TEMP_DIRECTORY = str(_config.temp_directory)
    
    SPEECH_MODELS = tuple(_config.speech_models)
    DEFAULT_SPEECH_MODEL = _config.default_speech_model
    SPEECH_MODEL_PATH = str(_config.speech_model_path)
    
    SUMMARY_MODELS = tuple(tuple(m) for m in _config.summary_models)
    DEFAULT_SUMMARY_MODEL = tuple(_config.default_summary_model)
    SUMMARY_MODEL_PATH = str(_config.summary_model_path)
    
    # Mantener nombres de directorios para compatibilidad
    DIRECTORY_NAME_MODEL = "models"
    DIRECTORY_NAME_TEMP = "temp"
    DIRECTORY_NAME_DATA = "data"
    DIRECTORY_NAME_UPLOADED_RECORDING_FILES = "uploaded_recordings"
    DIRECTORY_NAME_CONVERTED_RECORDING_FILES = "converted_audio_recordings"
    DIRECTORY_NAME_DATABASE = "db"
    
except ImportError:
    # Fallback si no hay configuración central
    DIRECTORY_NAME_MODEL = "models"
    DIRECTORY_NAME_TEMP = "temp"
    DIRECTORY_NAME_DATA = "data"
    DIRECTORY_NAME_UPLOADED_RECORDING_FILES = "uploaded_recordings"
    DIRECTORY_NAME_CONVERTED_RECORDING_FILES = "converted_audio_recordings"
    DIRECTORY_NAME_DATABASE = "db"
    
    ROOT_DIRECTORY = os.getcwd()
    
    BASE_MODEL_DIRECTORY = os.path.join(ROOT_DIRECTORY, DIRECTORY_NAME_MODEL)
    BASE_DATA_DIRECTORY = os.path.join(ROOT_DIRECTORY, DIRECTORY_NAME_DATA)
    BASE_DATA_UPLOADED_RECORDINGS_DIRECTORY = os.path.join(BASE_DATA_DIRECTORY, DIRECTORY_NAME_UPLOADED_RECORDING_FILES)
    BASE_DATA_CONVERTED_RECORDINGS_DIRECTORY = os.path.join(BASE_DATA_DIRECTORY, DIRECTORY_NAME_CONVERTED_RECORDING_FILES)
    BASE_DATABASE_DIRECTORY = os.path.join(ROOT_DIRECTORY, DIRECTORY_NAME_DATABASE)
    BASE_TEMP_DIRECTORY = os.path.join(ROOT_DIRECTORY, DIRECTORY_NAME_TEMP)
    
    SPEECH_MODELS = (
        "distil-whisper/distil-large-v3",
        "distil-whisper/distil-large-v2",
        "distil-whisper/distil-medium.en",
        "distil-whisper/distil-small.en",
        "openai/whisper-large-v3",
        "openai/whisper-large-v2",
        "openai/whisper-large-v1",
        "openai/whisper-medium",
        "openai/whisper-small"
    )
    
    DEFAULT_SPEECH_MODEL = "openai/whisper-large-v3"
    SPEECH_MODEL_PATH = os.path.join(BASE_MODEL_DIRECTORY, DEFAULT_SPEECH_MODEL)
    
    SUMMARY_MODELS = (
        ("bartowski/Phi-3-medium-128k-instruct-GGUF","Phi-3-medium-128k-instruct-Q6_K.gguf"),
        ("bartowski/Phi-3-medium-128k-instruct-GGUF", "Phi-3-medium-128k-instruct-Q5_K_S.gguf"),
        ("QuantFactory/Phi-3-mini-128k-instruct-GGUF","Phi-3-mini-128k-instruct.Q8_0.gguf"),
        ("QuantFactory/Phi-3-mini-4k-instruct-GGUF", "Phi-3-mini-4k-instruct.Q5_0.gguf"),
        ("QuantFactory/Phi-3-mini-128k-instruct-GGUF", "Phi-3-mini-128k-instruct.Q5_0.gguf"),
        ("QuantFactory/Phi-3-mini-128k-instruct-GGUF", "Phi-3-mini-128k-instruct.Q5_1.gguf"),
        ("QuantFactory/Phi-3-mini-128k-instruct-GGUF", "Phi-3-mini-128k-instruct.Q5_K_M.gguf"),
        ("QuantFactory/Phi-3-mini-128k-instruct-GGUF", "Phi-3-mini-128k-instruct.Q6_K.gguf"),
    )
    
    DEFAULT_SUMMARY_MODEL = ("QuantFactory/phi-3-mini-4k-instruct-gguf", "Phi-3-mini-4k-instruct.Q5_0.gguf")
    SUMMARY_MODEL_PATH = os.path.join(BASE_MODEL_DIRECTORY, DEFAULT_SUMMARY_MODEL[0])
