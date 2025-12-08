"""
Diarización de audio usando pyannote.audio para segmentación por turnos de hablantes.

Este módulo identifica quién habla y cuándo en una grabación de audio,
proporcionando segmentación por turnos que puede usarse para:
- Mejorar la clasificación (clasificar por turno o por hablante)
- Mejorar la sumarización (resumir por hablante o por turno)
- Análisis de interacciones entre participantes
"""

import torch
import torchaudio
# Suprimir warnings de torchcodec al importar pyannote.audio
# Estos warnings aparecen al importar, pero no afectan si pasamos el audio como diccionario
import warnings
warnings.filterwarnings("ignore", message=".*torchcodec.*")
warnings.filterwarnings("ignore", message=".*libtorchcodec.*")
warnings.filterwarnings("ignore", message=".*FFmpeg.*")

from pyannote.audio import Pipeline
from pathlib import Path
import sys
import os
from config import get_config
import json
import numpy as np

# Configuración global (se carga desde config.py)
_config = None

# Pipeline global para evitar recargar en cada llamada
_diarization_pipeline = None


def _get_config():
    """Obtiene la configuración centralizada"""
    global _config
    if _config is None:
        _config = get_config()
    return _config


def _load_diarization_pipeline():
    """
    Carga el pipeline de diarización de pyannote con lazy loading.
    
    PRIORIDAD: Si model_path está configurado, usa modelo local (OFFLINE).
    Si no, descarga desde HuggingFace usando el token.
    
    Usa pyannote/speaker-diarization-community-1 según documentación oficial.
    
    IMPORTANTE: Al pasar audio como diccionario {'waveform': tensor, 'sample_rate': sr},
    pyannote NO usará torchcodec para decodificar el audio.
    
    Returns:
        Pipeline: Pipeline de diarización de pyannote
    """
    global _diarization_pipeline
    
    if _diarization_pipeline is not None:
        return _diarization_pipeline
    
    print("[DIARIZATION] Loading pyannote speaker-diarization-community-1 pipeline...")
    print("[DIARIZATION] NOTE: Audio will be pre-loaded with torchaudio and passed as dict to avoid torchcodec")
    sys.stdout.flush()
    
    config = _get_config()
    model_path = config.pyannote_model_path
    huggingface_token = config.pyannote_huggingface_token
    model_name = config.pyannote_model_name
    
    try:
        # PRIORIDAD 1: Usar modelo local si está configurado (OFFLINE)
        if model_path and model_path.strip():
            model_path_obj = Path(model_path)
            # Verificar que el directorio existe y contiene config.yaml (requerido por pyannote)
            config_yaml = model_path_obj / "config.yaml"
            if model_path_obj.exists() and model_path_obj.is_dir() and config_yaml.exists():
                print(f"[DIARIZATION] Using LOCAL model (OFFLINE mode): {model_path}")
                print(f"[DIARIZATION] Config file found: {config_yaml}")
                print(f"[DIARIZATION] No internet connection required")
                sys.stdout.flush()
                _diarization_pipeline = Pipeline.from_pretrained(str(model_path_obj.resolve()))
                print(f"[DIARIZATION] Loaded pipeline from local path (OFFLINE)")
            else:
                print(f"[DIARIZATION] WARNING: Local model path issue:")
                print(f"[DIARIZATION]   Path exists: {model_path_obj.exists()}")
                print(f"[DIARIZATION]   Is directory: {model_path_obj.is_dir() if model_path_obj.exists() else 'N/A'}")
                print(f"[DIARIZATION]   Config.yaml exists: {config_yaml.exists() if model_path_obj.exists() else 'N/A'}")
                print(f"[DIARIZATION]   Expected config.yaml at: {config_yaml}")
                print(f"[DIARIZATION] Falling back to HuggingFace download...")
                sys.stdout.flush()
            else:
                print(f"[DIARIZATION] WARNING: Local model path does not exist: {model_path}")
                print(f"[DIARIZATION] Falling back to HuggingFace download...")
                sys.stdout.flush()
                # Continuar con descarga desde HuggingFace
                if huggingface_token:
                    _diarization_pipeline = Pipeline.from_pretrained(
                        model_name,
                        token=huggingface_token
                    )
                    print(f"[DIARIZATION] Loaded pipeline from HuggingFace with authentication token")
                else:
                    _diarization_pipeline = Pipeline.from_pretrained(model_name)
                    print(f"[DIARIZATION] Loaded pipeline from HuggingFace without authentication token")
        else:
            # PRIORIDAD 2: Descargar desde HuggingFace (requiere internet)
            print(f"[DIARIZATION] No local model path configured, downloading from HuggingFace...")
            print(f"[DIARIZATION] WARNING: This requires internet connection")
            sys.stdout.flush()
            if huggingface_token:
                _diarization_pipeline = Pipeline.from_pretrained(
                    model_name,
                    token=huggingface_token
                )
                print(f"[DIARIZATION] Loaded pipeline from HuggingFace with authentication token")
            else:
                _diarization_pipeline = Pipeline.from_pretrained(model_name)
                print(f"[DIARIZATION] Loaded pipeline from HuggingFace without authentication token")
        
        # Mover pipeline a GPU si está disponible (según documentación)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        if torch.cuda.is_available():
            print(f"[DIARIZATION] Moving pipeline to GPU: {torch.cuda.current_device()}")
            sys.stdout.flush()
            _diarization_pipeline = _diarization_pipeline.to(torch.device(device))
        
        print(f"[DIARIZATION] Pipeline loaded successfully on {device}")
        sys.stdout.flush()
        
        return _diarization_pipeline
        
    except Exception as e:
        print(f"[DIARIZATION] ERROR loading pipeline: {e}")
        import traceback
        traceback.print_exc()
        raise


def _load_audio_as_tensor(audio_path, target_sr=16000):
    """
    Carga audio usando torchaudio y lo convierte a tensor.
    
    Evita usar torchcodec que puede causar problemas de compatibilidad.
    Usa torchaudio.load() que NO requiere torchcodec.
    El audio se convierte a mono y se resamplea a target_sr (16kHz por defecto).
    
    Args:
        audio_path (str o Path): Ruta al archivo de audio
        target_sr (int): Sample rate objetivo (16kHz para pyannote)
        
    Returns:
        tuple: (waveform_tensor, sample_rate)
            waveform_tensor: torch.Tensor de forma (1, samples) - mono
            sample_rate: int - sample rate del audio cargado
    """
    audio_path = Path(audio_path) if not isinstance(audio_path, Path) else audio_path
    
    print(f"[DIARIZATION] Loading audio with torchaudio (avoiding torchcodec): {audio_path}")
    sys.stdout.flush()
    
    try:
        # Cargar audio con torchaudio (evita torchcodec completamente)
        # torchaudio.load() usa backend de audio que NO requiere torchcodec
        waveform_tensor, sample_rate = torchaudio.load(str(audio_path))
        
        print(f"[DIARIZATION] Audio loaded: shape={waveform_tensor.shape}, sr={sample_rate}Hz")
        sys.stdout.flush()
        
        # Convertir a mono si es estéreo (waveform es (channels, samples))
        if waveform_tensor.shape[0] > 1:
            print(f"[DIARIZATION] Converting stereo to mono (shape: {waveform_tensor.shape})")
            waveform_tensor = torch.mean(waveform_tensor, dim=0, keepdim=True)  # (1, samples)
        
        # Asegurar que tiene la dimensión de canal
        if len(waveform_tensor.shape) == 1:
            waveform_tensor = waveform_tensor.unsqueeze(0)  # (1, samples)
        
        # Resamplear a 16kHz si es necesario usando torchaudio
        if sample_rate != target_sr:
            print(f"[DIARIZATION] Resampling from {sample_rate}Hz to {target_sr}Hz using torchaudio")
            # Usar torchaudio.transforms.Resample para evitar dependencias adicionales
            resampler = torchaudio.transforms.Resample(sample_rate, target_sr)
            waveform_tensor = resampler(waveform_tensor)
            sample_rate = target_sr
        
        # Asegurar que es float32 (requerido por pyannote)
        if waveform_tensor.dtype != torch.float32:
            waveform_tensor = waveform_tensor.float()
        
        print(f"[DIARIZATION] Audio tensor prepared: shape={waveform_tensor.shape}, dtype={waveform_tensor.dtype}, sr={sample_rate}Hz")
        sys.stdout.flush()
        
        return waveform_tensor, sample_rate
        
    except Exception as e:
        print(f"[DIARIZATION] ERROR loading audio: {e}")
        import traceback
        traceback.print_exc()
        raise


def perform_diarization(audio_path):
    """
    Realiza diarización de un archivo de audio para identificar turnos de hablantes.
    
    Usa pyannote/speaker-diarization-community-1 según documentación oficial.
    Precarga el audio con soundfile (evita torchcodec) y lo pasa como diccionario.
    El audio debe ser mono y muestreado a 16kHz.
    
    Args:
        audio_path (str o Path): Ruta al archivo de audio
        
    Returns:
        dict: Diccionario con información de diarización:
            {
                'segments': [
                    {
                        'start': 0.0,
                        'end': 5.2,
                        'speaker': 'SPEAKER_00',
                        'duration': 5.2
                    },
                    ...
                ],
                'speakers': ['SPEAKER_00', 'SPEAKER_01', ...],
                'total_speakers': 2,
                'total_duration': 120.5,
                'speaking_time': {
                    'SPEAKER_00': 60.3,
                    'SPEAKER_01': 60.2
                }
            }
    """
    audio_path = Path(audio_path) if not isinstance(audio_path, Path) else audio_path
    
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    
    print(f"[DIARIZATION] Performing diarization on: {audio_path}")
    print(f"[DIARIZATION] Audio file exists: {audio_path.exists()}")
    sys.stdout.flush()
    
    try:
        # Cargar pipeline
        pipeline = _load_diarization_pipeline()
        
        # Precargar audio con torchaudio (evita torchcodec completamente)
        print(f"[DIARIZATION] Pre-loading audio with torchaudio (avoiding torchcodec)...")
        sys.stdout.flush()
        waveform_tensor, sample_rate = _load_audio_as_tensor(audio_path, target_sr=16000)
        
        # Realizar diarización pasando el diccionario según documentación oficial
        # Según documentación: output = pipeline({"waveform": waveform, "sample_rate": sample_rate})
        print(f"[DIARIZATION] Running diarization pipeline with pre-loaded audio...")
        sys.stdout.flush()
        
        # Pasar diccionario en lugar de ruta de archivo (evita torchcodec completamente)
        # Al pasar el diccionario, pyannote NO intentará usar torchcodec para decodificar
        audio_dict = {
            "waveform": waveform_tensor,
            "sample_rate": sample_rate
        }
        
        # Suprimir warnings de torchcodec durante la ejecución del pipeline
        # Ya que estamos pasando el audio pre-cargado, no se usará torchcodec
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=".*torchcodec.*")
            warnings.filterwarnings("ignore", message=".*libtorchcodec.*")
            warnings.filterwarnings("ignore", message=".*FFmpeg.*")
            diarization = pipeline(audio_dict)
        
        # Procesar resultados según documentación oficial
        # El output tiene speaker_diarization que se itera con itertracks
        segments = []
        speakers = set()
        speaking_time = {}
        total_duration = 0.0
        
        # Iterar sobre los turnos de hablantes
        # Según documentación: for turn, speaker in output.speaker_diarization
        # Pero la API real usa itertracks con yield_label
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            start = turn.start
            end = turn.end
            duration = end - start
            
            segment = {
                'start': start,
                'end': end,
                'speaker': speaker,
                'duration': duration
            }
            segments.append(segment)
            
            speakers.add(speaker)
            speaking_time[speaker] = speaking_time.get(speaker, 0.0) + duration
            total_duration = max(total_duration, end)
        
        speakers_list = sorted(list(speakers))
        
        print(f"[DIARIZATION] Diarization completed:")
        print(f"[DIARIZATION]   Total segments: {len(segments)}")
        print(f"[DIARIZATION]   Total speakers: {len(speakers_list)}")
        print(f"[DIARIZATION]   Speakers: {speakers_list}")
        print(f"[DIARIZATION]   Total duration: {total_duration:.2f}s")
        for speaker, time in speaking_time.items():
            print(f"[DIARIZATION]   {speaker}: {time:.2f}s ({time/total_duration*100:.1f}%)")
        sys.stdout.flush()
        
        return {
            'segments': segments,
            'speakers': speakers_list,
            'total_speakers': len(speakers_list),
            'total_duration': total_duration,
            'speaking_time': speaking_time
        }
        
    except Exception as e:
        print(f"[DIARIZATION] ERROR during diarization: {e}")
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        raise


def align_transcription_with_diarization(transcription_text, diarization_result, audio_duration=None):
    """
    Alinea la transcripción con los segmentos de diarización.
    
    Esta función divide la transcripción en segmentos correspondientes a cada turno
    de hablante, asumiendo que la transcripción está en orden cronológico.
    
    Args:
        transcription_text (str): Texto completo de la transcripción
        diarization_result (dict): Resultado de perform_diarization
        audio_duration (float, optional): Duración total del audio en segundos
        
    Returns:
        dict: Transcripción segmentada por turnos:
            {
                'full_text': '...',
                'segments': [
                    {
                        'start': 0.0,
                        'end': 5.2,
                        'speaker': 'SPEAKER_00',
                        'text': 'Fragmento de transcripción...',
                        'word_count': 25
                    },
                    ...
                ],
                'by_speaker': {
                    'SPEAKER_00': 'Todo el texto de este hablante...',
                    'SPEAKER_01': 'Todo el texto de este hablante...'
                }
            }
    """
    if not transcription_text or len(transcription_text.strip()) == 0:
        print("[DIARIZATION] WARNING: Empty transcription, cannot align")
        return {
            'full_text': '',
            'segments': [],
            'by_speaker': {}
        }
    
    segments = diarization_result.get('segments', [])
    total_duration = diarization_result.get('total_duration', audio_duration)
    
    if not segments:
        print("[DIARIZATION] WARNING: No diarization segments, returning full text")
        return {
            'full_text': transcription_text,
            'segments': [],
            'by_speaker': {}
        }
    
    print(f"[DIARIZATION] Aligning transcription with {len(segments)} segments")
    print(f"[DIARIZATION] Transcription length: {len(transcription_text)} characters")
    sys.stdout.flush()
    
    # Dividir transcripción en palabras
    words = transcription_text.split()
    total_words = len(words)
    
    # Calcular palabras por segundo (aproximado)
    if total_duration and total_duration > 0:
        words_per_second = total_words / total_duration
    else:
        # Estimación conservadora: 2 palabras por segundo
        words_per_second = 2.0
    
    # Asignar texto a cada segmento basándose en la duración
    aligned_segments = []
    current_word_idx = 0
    
    for segment in segments:
        start = segment['start']
        end = segment['end']
        duration = segment['duration']
        speaker = segment['speaker']
        
        # Calcular cuántas palabras corresponden a este segmento
        words_in_segment = int(duration * words_per_second)
        
        # Asegurar que no excedamos el total de palabras
        if current_word_idx + words_in_segment > total_words:
            words_in_segment = total_words - current_word_idx
        
        # Extraer palabras para este segmento
        segment_words = words[current_word_idx:current_word_idx + words_in_segment]
        segment_text = ' '.join(segment_words)
        
        aligned_segment = {
            'start': start,
            'end': end,
            'speaker': speaker,
            'text': segment_text,
            'word_count': len(segment_words),
            'duration': duration
        }
        aligned_segments.append(aligned_segment)
        
        current_word_idx += words_in_segment
        
        if current_word_idx >= total_words:
            break
    
    # Agrupar texto por hablante
    by_speaker = {}
    for segment in aligned_segments:
        speaker = segment['speaker']
        if speaker not in by_speaker:
            by_speaker[speaker] = []
        by_speaker[speaker].append(segment['text'])
    
    # Unir textos por hablante
    by_speaker_text = {
        speaker: ' '.join(texts) 
        for speaker, texts in by_speaker.items()
    }
    
    print(f"[DIARIZATION] Alignment completed:")
    print(f"[DIARIZATION]   Aligned segments: {len(aligned_segments)}")
    print(f"[DIARIZATION]   Speakers with text: {len(by_speaker_text)}")
    sys.stdout.flush()
    
    return {
        'full_text': transcription_text,
        'segments': aligned_segments,
        'by_speaker': by_speaker_text
    }


def get_diarization_summary(diarization_result, aligned_transcription=None):
    """
    Genera un resumen legible de la diarización.
    
    Args:
        diarization_result (dict): Resultado de perform_diarization
        aligned_transcription (dict, optional): Resultado de align_transcription_with_diarization
        
    Returns:
        str: Resumen formateado de la diarización
    """
    total_speakers = diarization_result.get('total_speakers', 0)
    total_duration = diarization_result.get('total_duration', 0.0)
    speaking_time = diarization_result.get('speaking_time', {})
    segments = diarization_result.get('segments', [])
    
    summary = f"**Speaker Diarization Summary**\n\n"
    summary += f"- **Total Speakers**: {total_speakers}\n"
    summary += f"- **Total Duration**: {total_duration:.2f} seconds ({total_duration/60:.2f} minutes)\n"
    summary += f"- **Total Segments**: {len(segments)}\n\n"
    
    summary += f"**Speaking Time Distribution**:\n"
    for speaker in sorted(speaking_time.keys()):
        time = speaking_time[speaker]
        percentage = (time / total_duration * 100) if total_duration > 0 else 0
        summary += f"- {speaker}: {time:.2f}s ({percentage:.1f}%)\n"
    
    if aligned_transcription:
        by_speaker = aligned_transcription.get('by_speaker', {})
        summary += f"\n**Transcription by Speaker**:\n"
        for speaker in sorted(by_speaker.keys()):
            text = by_speaker[speaker]
            word_count = len(text.split())
            summary += f"\n### {speaker} ({word_count} words):\n"
            # Limitar a primeros 200 caracteres por hablante en el resumen
            preview = text[:200] + "..." if len(text) > 200 else text
            summary += f"{preview}\n"
    
    return summary

