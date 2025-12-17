"""
Utilidades para mejorar el workflow de procesamiento de audio.

Incluye:
- Validación de entrada
- Retry logic
- Checkpoints
- Métricas de rendimiento
- Validación de resultados
"""

import os
import json
import time
import gc
from pathlib import Path
from typing import Dict, Tuple, Optional, Any, Callable
from functools import wraps
import torch


class ProcessingMetrics:
    """Clase para medir métricas de rendimiento del procesamiento"""
    
    def __init__(self):
        self.start_time = time.time()
        self.steps = {}
        self.memory_usage = {}
    
    def start_step(self, step_name: str):
        """Inicia medición de un paso"""
        self.steps[step_name] = {
            'start': time.time(),
            'memory_before': self._get_memory_usage()
        }
        print(f"[METRICS] Starting step: {step_name}")
    
    def end_step(self, step_name: str):
        """Termina medición de un paso"""
        if step_name in self.steps:
            duration = time.time() - self.steps[step_name]['start']
            memory_after = self._get_memory_usage()
            memory_delta = memory_after - self.steps[step_name].get('memory_before', 0)
            
            self.steps[step_name].update({
                'duration': duration,
                'memory_after': memory_after,
                'memory_delta': memory_delta
            })
            print(f"[METRICS] Step '{step_name}' completed in {duration:.2f}s (memory delta: {memory_delta:.2f} MB)")
    
    def _get_memory_usage(self) -> float:
        """Obtiene uso de memoria en MB"""
        try:
            import psutil
            process = psutil.Process(os.getpid())
            return process.memory_info().rss / 1024 / 1024  # MB
        except ImportError:
            # Si no hay psutil, usar torch si está disponible
            if torch.cuda.is_available():
                return torch.cuda.memory_allocated() / 1024 / 1024  # MB
            return 0.0
    
    def get_summary(self) -> Dict[str, Any]:
        """Obtiene resumen de métricas"""
        total = time.time() - self.start_time
        return {
            'total_duration': total,
            'steps': {k: {
                'duration': v.get('duration', 0),
                'memory_delta': v.get('memory_delta', 0)
            } for k, v in self.steps.items()},
            'total_steps': len(self.steps),
            'average_step_duration': total / len(self.steps) if self.steps else 0
        }


def validate_audio_file(audio_path: str) -> Tuple[bool, Dict[str, Any]]:
    """
    Valida archivo de audio antes de procesar.
    
    Returns:
        (is_valid, validation_results)
    """
    audio_path_obj = Path(audio_path)
    checks = {
        'exists': False,
        'readable': False,
        'format_valid': False,
        'size_valid': False,
        'not_empty': False
    }
    errors = []
    
    # Verificar existencia
    if not audio_path_obj.exists():
        errors.append(f"File does not exist: {audio_path}")
        return False, {'checks': checks, 'errors': errors}
    checks['exists'] = True
    
    # Verificar lectura
    if not os.access(audio_path, os.R_OK):
        errors.append(f"File is not readable: {audio_path}")
        return False, {'checks': checks, 'errors': errors}
    checks['readable'] = True
    
    # Verificar formato
    valid_formats = ['.mp4', '.wav', '.mp3', '.m4a', '.flac', '.ogg']
    if audio_path_obj.suffix.lower() not in valid_formats:
        errors.append(f"Invalid audio format: {audio_path_obj.suffix}. Valid formats: {valid_formats}")
        return False, {'checks': checks, 'errors': errors}
    checks['format_valid'] = True
    
    # Verificar tamaño
    try:
        file_size = os.path.getsize(audio_path)
        checks['not_empty'] = file_size > 0
        checks['size_valid'] = file_size < 500 * 1024 * 1024  # 500MB máximo
        
        if not checks['not_empty']:
            errors.append("File is empty (0 bytes)")
        if not checks['size_valid']:
            errors.append(f"File too large: {file_size / 1024 / 1024:.2f} MB (max 500MB)")
    except OSError as e:
        errors.append(f"Cannot get file size: {e}")
        return False, {'checks': checks, 'errors': errors}
    
    is_valid = all(checks.values())
    return is_valid, {'checks': checks, 'errors': errors, 'file_size_mb': file_size / 1024 / 1024}


def validate_transcription(text: str, audio_duration: Optional[float] = None) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Valida calidad de transcripción.
    
    Returns:
        (is_valid, message, details)
    """
    details = {}
    
    # Verificar que no esté vacía
    if not text or len(text.strip()) == 0:
        return False, "Transcription is empty", details
    
    # Contar palabras
    words = text.split()
    word_count = len(words)
    details['word_count'] = word_count
    
    if word_count < 10:
        return False, f"Transcription too short ({word_count} words, minimum 10)", details
    
    # Verificar ratio palabras/duración si tenemos duración
    if audio_duration and audio_duration > 0:
        words_per_second = word_count / audio_duration
        details['words_per_second'] = words_per_second
        details['audio_duration'] = audio_duration
        
        if words_per_second < 0.3:
            return False, f"Too few words per second ({words_per_second:.2f}, minimum 0.3)", details
        if words_per_second > 5.0:
            return False, f"Too many words per second ({words_per_second:.2f}, maximum 5.0)", details
    
    # Verificar caracteres
    char_count = len(text)
    details['char_count'] = char_count
    
    # Verificar que tenga al menos algunas letras (no solo números/puntuación)
    letters = sum(1 for c in text if c.isalpha())
    if letters < 20:
        return False, f"Too few letters in transcription ({letters}, minimum 20)", details
    
    details['letter_count'] = letters
    
    return True, "Transcription is valid", details


def validate_diarization(diarization_result: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Valida que la diarización tenga sentido.
    
    Returns:
        (is_valid, message, details)
    """
    if not diarization_result:
        return False, "Diarization result is None", {}
    
    details = {}
    errors = []
    
    # Verificar número de speakers
    total_speakers = diarization_result.get('total_speakers', 0)
    details['total_speakers'] = total_speakers
    
    if total_speakers < 1:
        errors.append(f"Invalid number of speakers: {total_speakers}")
    elif total_speakers > 10:
        errors.append(f"Too many speakers detected: {total_speakers} (max 10)")
    
    # Verificar segmentos
    segments = diarization_result.get('segments', [])
    segment_count = len(segments)
    details['segment_count'] = segment_count
    
    if segment_count == 0:
        errors.append("No segments found in diarization")
    
    # Verificar que no todos los segmentos sean del mismo speaker
    if segment_count > 0:
        unique_speakers = set(seg.get('speaker', 'UNKNOWN') for seg in segments)
        details['unique_speakers'] = len(unique_speakers)
        
        if len(unique_speakers) == 1 and total_speakers > 1:
            errors.append("All segments have the same speaker but total_speakers > 1")
    
    # Verificar duración total
    if segments:
        total_duration = max(seg.get('end', 0) for seg in segments)
        details['total_duration'] = total_duration
        
        if total_duration <= 0:
            errors.append(f"Invalid total duration: {total_duration}")
    
    is_valid = len(errors) == 0
    message = "Diarization is valid" if is_valid else "; ".join(errors)
    
    return is_valid, message, details


def retry_on_failure(max_retries: int = 3, backoff_factor: float = 2.0, exceptions: tuple = (Exception,)):
    """
    Decorador para reintentar función en caso de fallo.
    
    Args:
        max_retries: Número máximo de reintentos
        backoff_factor: Factor de espera exponencial
        exceptions: Tupla de excepciones a capturar
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt == max_retries - 1:
                        print(f"[RETRY] All {max_retries} attempts failed for {func.__name__}")
                        raise
                    
                    wait_time = backoff_factor ** attempt
                    print(f"[RETRY] Attempt {attempt + 1}/{max_retries} failed for {func.__name__}: {e}")
                    print(f"[RETRY] Retrying in {wait_time:.1f}s...")
                    time.sleep(wait_time)
            
            # No debería llegar aquí, pero por si acaso
            if last_exception:
                raise last_exception
            return None
        return wrapper
    return decorator


def save_checkpoint(task_id: str, step: str, data: Dict[str, Any], checkpoint_dir: str = "data/checkpoints") -> Path:
    """
    Guarda checkpoint intermedio.
    
    Returns:
        Path al archivo de checkpoint
    """
    checkpoint_path = Path(checkpoint_dir)
    checkpoint_path.mkdir(parents=True, exist_ok=True)
    
    checkpoint_file = checkpoint_path / f"{task_id}_{step}.json"
    
    checkpoint_data = {
        'task_id': task_id,
        'step': step,
        'timestamp': time.time(),
        'data': data
    }
    
    with open(checkpoint_file, 'w', encoding='utf-8') as f:
        json.dump(checkpoint_data, f, indent=2, ensure_ascii=False)
    
    print(f"[CHECKPOINT] Saved checkpoint for step '{step}' to {checkpoint_file}")
    return checkpoint_file


def load_checkpoint(task_id: str, step: str, checkpoint_dir: str = "data/checkpoints") -> Optional[Dict[str, Any]]:
    """
    Carga checkpoint intermedio.
    
    Returns:
        Datos del checkpoint o None si no existe
    """
    checkpoint_file = Path(checkpoint_dir) / f"{task_id}_{step}.json"
    
    if not checkpoint_file.exists():
        return None
    
    try:
        with open(checkpoint_file, 'r', encoding='utf-8') as f:
            checkpoint_data = json.load(f)
        
        print(f"[CHECKPOINT] Loaded checkpoint for step '{step}' from {checkpoint_file}")
        return checkpoint_data.get('data')
    except Exception as e:
        print(f"[CHECKPOINT] ERROR loading checkpoint: {e}")
        return None


def clear_memory_cache(use_cuda: bool = True):
    """
    Limpia caché de memoria (CPU y GPU si está disponible).
    """
    # Limpiar caché de Python
    gc.collect()
    
    # Limpiar caché de CUDA si está disponible
    if use_cuda and torch.cuda.is_available():
        try:
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
            print("[MEMORY] CUDA cache cleared")
        except RuntimeError:
            # Ignorar errores de CUDA en procesos forkeados
            pass
    
    print("[MEMORY] Memory cache cleared")


def validate_classification_result(classification_result: Dict[str, Any], transcription_text: str) -> Tuple[bool, str]:
    """
    Valida que el resultado de clasificación tenga sentido.
    
    Returns:
        (is_valid, message)
    """
    if not classification_result:
        return False, "Classification result is None"
    
    label = classification_result.get('label', '')
    score = classification_result.get('score', 0.0)
    
    # Verificar que tenga label y score válidos
    if not label or label == 'unknown':
        return False, f"Invalid classification label: {label}"
    
    if score <= 0.0 or score > 1.0:
        return False, f"Invalid classification score: {score}"
    
    # Verificar que el label no sea "private personal conversation" si hay palabras clave bancarias
    # (esto ya se hace en classify_transcription, pero validamos aquí también)
    banking_keywords = ['account', 'balance', 'transfer', 'payment', 'loan', 'credit', 'bank',
                       'cuenta', 'saldo', 'transferencia', 'pago', 'préstamo', 'crédito', 'banco']
    
    text_lower = transcription_text.lower()
    has_banking = sum(1 for kw in banking_keywords if kw in text_lower) >= 2
    
    if has_banking and label == 'private personal conversation':
        return False, "Classification is 'private personal conversation' but text has banking keywords"
    
    return True, "Classification result is valid"


