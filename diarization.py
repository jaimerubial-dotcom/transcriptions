"""
Diarización de audio usando resemblyzer para segmentación por turnos de hablantes.

Este módulo identifica quién habla y cuándo en una grabación de audio,
proporcionando segmentación por turnos que puede usarse para:
- Mejorar la clasificación (clasificar por turno o por hablante)
- Mejorar la sumarización (resumir por hablante o por turno)
- Análisis de interacciones entre participantes

Método soportado:
- resemblyzer: Completamente offline, modelos incluidos en el paquete

IMPORTANTE: resemblyzer funciona completamente OFFLINE, no requiere descarga de modelos.
"""

import torch
import torchaudio
import numpy as np
from pathlib import Path
import sys
import os
from config import get_config
import json
from typing import Dict, List, Tuple, Optional

# Suprimir warnings innecesarios
import warnings
warnings.filterwarnings("ignore", message=".*torchcodec.*")
warnings.filterwarnings("ignore", message=".*libtorchcodec.*")
warnings.filterwarnings("ignore", message=".*FFmpeg.*")

try:
    from resemblyzer import VoiceEncoder, preprocess_wav
    from resemblyzer.hparams import sampling_rate as RESEMBLYZER_SR
    RESEMBLYZER_AVAILABLE = True
except ImportError:
    RESEMBLYZER_AVAILABLE = False
    print("[DIARIZATION] WARNING: resemblyzer not installed. Install with: pip install resemblyzer")
    print("[DIARIZATION] Falling back to simple time-based segmentation")

try:
    from scipy.cluster.hierarchy import linkage, fcluster
    from scipy.spatial.distance import squareform
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    print("[DIARIZATION] WARNING: scipy not installed. Install with: pip install scipy")

# NVIDIA NeMo ha sido removido - solo usamos resemblyzer

# Configuración global (se carga desde config.py)
_config = None


def _get_config():
    """Obtiene la configuración centralizada"""
    global _config
    if _config is None:
        _config = get_config()
    return _config


def _load_audio_as_tensor(audio_path, target_sr=16000):
    """
    Carga audio usando torchaudio y lo convierte al formato requerido.
    
    Args:
        audio_path: Ruta al archivo de audio
        target_sr: Sample rate objetivo (16kHz para resemblyzer)
    
    Returns:
        tuple: (waveform_tensor, sample_rate)
    """
    audio_path = Path(audio_path) if not isinstance(audio_path, Path) else audio_path
    
    print(f"[DIARIZATION] Loading audio with torchaudio: {audio_path}")
    sys.stdout.flush()
    
    # Cargar audio con torchaudio
    waveform_tensor, sample_rate = torchaudio.load(str(audio_path))
    
    # Convertir a mono si es estéreo
    if waveform_tensor.shape[0] > 1:
        waveform_tensor = torch.mean(waveform_tensor, dim=0, keepdim=True)
        print(f"[DIARIZATION] Converted stereo to mono")
    
    # Resamplear a target_sr si es necesario
    if sample_rate != target_sr:
        resampler = torchaudio.transforms.Resample(sample_rate, target_sr)
        waveform_tensor = resampler(waveform_tensor)
        print(f"[DIARIZATION] Resampled from {sample_rate}Hz to {target_sr}Hz")
    
    # Asegurar que es float32
    waveform_tensor = waveform_tensor.float()
    
    # Convertir a numpy para resemblyzer (espera (samples,) no (1, samples))
    waveform_np = waveform_tensor.squeeze().numpy()
    
    print(f"[DIARIZATION] Audio loaded: shape={waveform_np.shape}, sr={target_sr}")
    sys.stdout.flush()
    
    return waveform_np, target_sr


def _segment_audio(waveform: np.ndarray, sample_rate: int, segment_length: float = 1.5, overlap: float = 0.5) -> List[Tuple[float, float, np.ndarray]]:
    """
    Segmenta el audio en ventanas para análisis de embeddings.
    
    Args:
        waveform: Array de audio
        sample_rate: Sample rate
        segment_length: Longitud de cada segmento en segundos
        overlap: Solapamiento entre segmentos en segundos
    
    Returns:
        Lista de tuplas (start_time, end_time, segment_audio)
    """
    segment_samples = int(segment_length * sample_rate)
    overlap_samples = int(overlap * sample_rate)
    step_samples = segment_samples - overlap_samples
    
    segments = []
    for start_sample in range(0, len(waveform) - segment_samples + 1, step_samples):
        end_sample = start_sample + segment_samples
        segment = waveform[start_sample:end_sample]
        start_time = start_sample / sample_rate
        end_time = end_sample / sample_rate
        segments.append((start_time, end_time, segment))
    
    return segments


def _perform_diarization_resemblyzer(audio_path: Path) -> Optional[Dict]:
    """
    Realiza diarización usando resemblyzer (completamente offline).
    
    Args:
        audio_path: Ruta al archivo de audio
    
    Returns:
        Dict con información de diarización
    """
    print(f"[DIARIZATION] Using resemblyzer (COMPLETELY OFFLINE, no internet required)")
    sys.stdout.flush()
    
    # Verificar que resemblyzer está disponible
    if not RESEMBLYZER_AVAILABLE:
        print("[DIARIZATION] ERROR: resemblyzer not available. Install with: pip install resemblyzer")
        return None
    
    if not SCIPY_AVAILABLE:
        print("[DIARIZATION] ERROR: scipy not available. Install with: pip install scipy")
        return None
    
    try:
        # Cargar audio
        print(f"[DIARIZATION] Loading audio...")
        sys.stdout.flush()
        waveform_np, sample_rate = _load_audio_as_tensor(audio_path, target_sr=RESEMBLYZER_SR)
        
        # Preprocesar audio para resemblyzer
        print(f"[DIARIZATION] Preprocessing audio for resemblyzer...")
        sys.stdout.flush()
        wav = preprocess_wav(waveform_np, source_sr=sample_rate)
        
        # Cargar encoder de voz (completamente offline, no requiere descarga)
        print(f"[DIARIZATION] Loading voice encoder (offline, no download required)...")
        sys.stdout.flush()
        encoder = VoiceEncoder()
        
        # Segmentar audio en ventanas (usar parámetros configurables)
        print(f"[DIARIZATION] Segmenting audio into windows...")
        sys.stdout.flush()
        config = _get_config()
        segment_length = config._config.get('diarization', {}).get('segment_length', 3.0)
        segment_overlap = config._config.get('diarization', {}).get('segment_overlap', 0.2)
        print(f"[DIARIZATION] Using segment_length={segment_length}s, overlap={segment_overlap}s")
        segments = _segment_audio(wav, sample_rate, segment_length=segment_length, overlap=segment_overlap)
        
        # Calcular embeddings para cada segmento
        print(f"[DIARIZATION] Computing voice embeddings for {len(segments)} segments...")
        sys.stdout.flush()
        embeddings = []
        segment_times = []
        
        for start_time, end_time, segment_audio in segments:
            # Calcular embedding del segmento
            embedding = encoder.embed_utterance(segment_audio)
            embeddings.append(embedding)
            segment_times.append((start_time, end_time))
        
        embeddings = np.array(embeddings)
        print(f"[DIARIZATION] Computed {len(embeddings)} embeddings")
        sys.stdout.flush()
        
        # Clustering de embeddings para identificar speakers
        print(f"[DIARIZATION] Clustering embeddings to identify speakers...")
        sys.stdout.flush()
        
        # Calcular matriz de distancias
        from sklearn.metrics.pairwise import cosine_distances
        try:
            distance_matrix = cosine_distances(embeddings)
        except ImportError:
            # Fallback si sklearn no está disponible
            print("[DIARIZATION] sklearn not available, using scipy for clustering")
            # Calcular distancias coseno manualmente
            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            normalized = embeddings / norms
            distance_matrix = 1 - np.dot(normalized, normalized.T)
        
        # Convertir a formato condensado para linkage
        condensed_distances = squareform(distance_matrix, checks=False)
        
        # Clustering jerárquico
        linkage_matrix = linkage(condensed_distances, method='average')
        
        # Determinar número óptimo de clusters (usando threshold más conservador)
        config = _get_config()
        threshold_percentile = config._config.get('diarization', {}).get('clustering_threshold_percentile', 80)
        max_speakers = config._config.get('diarization', {}).get('max_speakers', 4)
        min_segment_duration = config._config.get('diarization', {}).get('min_segment_duration', 0.5)
        force_two_speakers = config._config.get('diarization', {}).get('force_two_speakers', True)
        
        audio_duration = len(wav) / sample_rate
        
        # MEJORA: Para conversaciones bancarias típicas (agente-caller), forzar máximo 2 speakers
        # Esto es más conservador y reduce falsos positivos
        if force_two_speakers:
            # Para la mayoría de conversaciones bancarias, esperamos 2 speakers (agente y cliente)
            # Solo permitir más si el audio es muy largo (> 5 minutos) y hay evidencia clara
            if audio_duration < 300:  # Menos de 5 minutos
                max_speakers = 2
                print(f"[DIARIZATION] Forcing max_speakers=2 for typical agent-caller conversation (< 5min)")
            else:
                # Para audios muy largos, permitir hasta 3 por si hay un supervisor o transferencia
                max_speakers = min(max_speakers, 3)
                print(f"[DIARIZATION] Allowing max_speakers=3 for long conversation (> 5min)")
        else:
            # Si no se fuerza, usar lógica adaptativa más conservadora
            if audio_duration < 30:
                max_speakers = min(max_speakers, 2)
            elif audio_duration < 120:
                max_speakers = min(max_speakers, 3)
            elif audio_duration < 300:
                max_speakers = min(max_speakers, 4)
        
        # Usar un threshold más alto por defecto para agrupar más agresivamente
        # Esto reduce la detección de speakers falsos causados por variaciones en la voz
        threshold = np.percentile(linkage_matrix[:, 2], threshold_percentile)
        print(f"[DIARIZATION] Using clustering threshold percentile: {threshold_percentile}%")
        print(f"[DIARIZATION] Audio duration: {audio_duration:.2f}s, max_speakers: {max_speakers}")
        
        cluster_labels = fcluster(linkage_matrix, threshold, criterion='distance')
        num_speakers_detected = len(np.unique(cluster_labels))
        
        # Si detectamos demasiados speakers, usar un threshold más alto iterativamente
        # Ser más agresivo en reducir el número de speakers
        iteration = 0
        max_iterations = 5  # Aumentar iteraciones para ser más agresivo
        while num_speakers_detected > max_speakers and iteration < max_iterations:
            iteration += 1
            print(f"[DIARIZATION] Detected {num_speakers_detected} speakers, applying stricter threshold (max: {max_speakers}, iteration {iteration}/{max_iterations})...")
            # Usar un threshold más alto para reducir el número de clusters
            # Incrementar más agresivamente (10% por iteración en lugar de 5%)
            stricter_percentile = min(98, threshold_percentile + (iteration * 10))
            threshold = np.percentile(linkage_matrix[:, 2], stricter_percentile)
            cluster_labels = fcluster(linkage_matrix, threshold, criterion='distance')
            num_speakers_detected = len(np.unique(cluster_labels))
            print(f"[DIARIZATION] After stricter threshold ({stricter_percentile}%): {num_speakers_detected} speakers")
        
        # Si después de todas las iteraciones aún tenemos más speakers de los esperados,
        # forzar a max_speakers usando el método 'maxclust'
        if num_speakers_detected > max_speakers:
            print(f"[DIARIZATION] WARNING: Still detecting {num_speakers_detected} speakers after threshold adjustment, forcing to {max_speakers} using maxclust method")
            cluster_labels = fcluster(linkage_matrix, max_speakers, criterion='maxclust')
            num_speakers_detected = len(np.unique(cluster_labels))
            print(f"[DIARIZATION] After forcing maxclust: {num_speakers_detected} speakers")
        
        num_speakers = num_speakers_detected
        print(f"[DIARIZATION] Identified {num_speakers} speakers")
        sys.stdout.flush()
        
        # Crear segmentos de diarización y fusionar segmentos consecutivos del mismo speaker
        diarization_segments = []
        speaker_times = {}
        
        # Filtrar y fusionar segmentos consecutivos del mismo speaker
        # min_segment_duration ya está cargado desde config arriba
        current_speaker = None
        current_start = None
        current_end = None
        
        for i, (start_time, end_time) in enumerate(segment_times):
            speaker_id = f"SPEAKER_{cluster_labels[i]-1:02d}"
            segment_duration = end_time - start_time
            
            # Filtrar segmentos muy cortos (probablemente ruido)
            if segment_duration < min_segment_duration:
                continue
            
            # Si es el mismo speaker y el segmento es consecutivo (gap < 1s), fusionar
            if (current_speaker == speaker_id and 
                current_end is not None and 
                start_time - current_end < 1.0):
                # Fusionar con el segmento anterior
                current_end = end_time
            else:
                # Guardar el segmento anterior si existe
                if current_speaker is not None and current_start is not None:
                    final_duration = current_end - current_start
                    if final_duration >= min_segment_duration:
                        diarization_segments.append({
                            'start': current_start,
                            'end': current_end,
                            'speaker': current_speaker
                        })
                        if current_speaker not in speaker_times:
                            speaker_times[current_speaker] = 0.0
                        speaker_times[current_speaker] += final_duration
                
                # Iniciar nuevo segmento
                current_speaker = speaker_id
                current_start = start_time
                current_end = end_time
        
        # Guardar el último segmento
        if current_speaker is not None and current_start is not None:
            final_duration = current_end - current_start
            if final_duration >= min_segment_duration:
                diarization_segments.append({
                    'start': current_start,
                    'end': current_end,
                    'speaker': current_speaker
                })
                if current_speaker not in speaker_times:
                    speaker_times[current_speaker] = 0.0
                speaker_times[current_speaker] += final_duration
        
        print(f"[DIARIZATION] After merging consecutive segments: {len(diarization_segments)} segments")
        sys.stdout.flush()
        
        # Obtener lista única de speakers
        unique_speakers = sorted(speaker_times.keys())
        
        # Calcular duración total
        total_duration = len(wav) / sample_rate
        
        result = {
            'segments': diarization_segments,
            'speakers': unique_speakers,
            'total_speakers': num_speakers,
            'total_duration': total_duration,
            'speaking_time': speaker_times
        }
        
        print(f"[DIARIZATION] Diarization complete:")
        print(f"[DIARIZATION]   Total speakers: {num_speakers}")
        print(f"[DIARIZATION]   Total duration: {total_duration:.2f}s")
        for speaker, time in speaker_times.items():
            print(f"[DIARIZATION]   {speaker}: {time:.2f}s ({time/total_duration*100:.1f}%)")
        sys.stdout.flush()
        
        return result
        
    except Exception as e:
        print(f"[DIARIZATION] ERROR during resemblyzer diarization: {e}")
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        return None


def perform_diarization(audio_path: str, method: Optional[str] = None) -> Optional[Dict]:
    """
    Realiza diarización de speakers usando resemblyzer.
    
    Args:
        audio_path: Ruta al archivo de audio
        method: Método a usar (solo 'resemblyzer' es soportado). Si es None, usa la configuración.
    
    Returns:
        Dict con información de diarización:
        {
            'segments': [
                {
                    'start': 0.0,
                    'end': 5.2,
                    'speaker': 'SPEAKER_00'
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
    
    # Obtener método de la configuración si no se especifica
    if method is None:
        config = _get_config()
        method = config.diarization_method
    
    print(f"[DIARIZATION] Performing diarization on: {audio_path}")
    print(f"[DIARIZATION] Method: {method}")
    print(f"[DIARIZATION] Audio file exists: {audio_path.exists()}")
    sys.stdout.flush()
    
    # Solo resemblyzer está soportado
    if method.lower() == 'resemblyzer':
        return _perform_diarization_resemblyzer(audio_path)
    else:
        print(f"[DIARIZATION] WARNING: Method '{method}' not supported. Using 'resemblyzer' instead.")
        return _perform_diarization_resemblyzer(audio_path)


def align_transcription_with_diarization(transcription_text: str, diarization_result: Dict, audio_duration: Optional[float] = None) -> List[Dict]:
    """
    Alinea la transcripción con los segmentos de diarización.
    
    Divide la transcripción proporcionalmente entre los segmentos basándose
    en la duración de cada segmento.
    
    Args:
        transcription_text: Texto de la transcripción
        diarization_result: Resultado de perform_diarization
        audio_duration: Duración del audio en segundos (opcional, se calcula automáticamente si no se proporciona)
    
    Returns:
        Lista de segmentos alineados con texto
    """
    if not diarization_result or not transcription_text:
        print(f"[DIARIZATION] WARNING: align_transcription_with_diarization called with empty data")
        print(f"[DIARIZATION]   diarization_result: {diarization_result is not None}")
        print(f"[DIARIZATION]   transcription_text length: {len(transcription_text) if transcription_text else 0}")
        return []
    
    segments = diarization_result.get('segments', [])
    if not segments:
        return []
    
    # Calcular duración total
    total_duration = diarization_result.get('total_duration', 0.0)
    if total_duration <= 0:
        # Calcular desde los segmentos
        if segments:
            total_duration = max(seg.get('end', 0.0) for seg in segments)
    
    if total_duration <= 0:
        # Si no hay duración, distribuir equitativamente
        words = transcription_text.split()
        words_per_segment = len(words) // len(segments) if segments else 0
        aligned_segments = []
        word_idx = 0
        
        for i, segment in enumerate(segments):
            # Último segmento toma las palabras restantes
            if i == len(segments) - 1:
                segment_words = words[word_idx:]
            else:
                segment_words = words[word_idx:word_idx + words_per_segment]
                word_idx += words_per_segment
            
            aligned_segments.append({
                'start': segment.get('start', 0.0),
                'end': segment.get('end', 0.0),
                'speaker': segment.get('speaker', 'UNKNOWN'),
                'text': ' '.join(segment_words) if segment_words else ''
            })
        
        return aligned_segments
    
    # Dividir transcripción proporcionalmente por duración
    # MEJORA: Agrupar segmentos consecutivos del mismo speaker antes de alinear
    words = transcription_text.split()
    total_words = len(words)
    print(f"[DIARIZATION] Aligning transcription: {total_words} words across {len(segments)} segments")
    print(f"[DIARIZATION] Total duration: {total_duration}s")
    
    # Agrupar segmentos consecutivos del mismo speaker
    merged_segments = []
    current_speaker = None
    current_start = None
    current_end = None
    
    for segment in segments:
        speaker = segment.get('speaker', 'UNKNOWN')
        start_time = segment.get('start', 0.0)
        end_time = segment.get('end', 0.0)
        
        if current_speaker == speaker and current_end is not None:
            # Mismo speaker, fusionar segmento
            current_end = end_time
        else:
            # Nuevo speaker o primer segmento
            if current_speaker is not None:
                # Guardar segmento anterior
                merged_segments.append({
                    'start': current_start,
                    'end': current_end,
                    'speaker': current_speaker,
                    'duration': current_end - current_start
                })
            current_speaker = speaker
            current_start = start_time
            current_end = end_time
    
    # Guardar último segmento
    if current_speaker is not None:
        merged_segments.append({
            'start': current_start,
            'end': current_end,
            'speaker': current_speaker,
            'duration': current_end - current_start
        })
    
    print(f"[DIARIZATION] After merging consecutive segments: {len(merged_segments)} speaker segments")
    
    # Ahora alinear palabras con los segmentos fusionados
    aligned_segments = []
    word_idx = 0
    
    for i, segment in enumerate(merged_segments):
        duration = segment['duration']
        
        # Calcular proporción de palabras para este segmento
        if i == len(merged_segments) - 1:
            # Último segmento toma las palabras restantes
            segment_words = words[word_idx:]
        else:
            proportion = duration / total_duration if total_duration > 0 else 1.0 / len(merged_segments)
            num_words = max(1, int(total_words * proportion))
            segment_words = words[word_idx:word_idx + num_words]
            word_idx += num_words
        
        segment_text = ' '.join(segment_words) if segment_words else ''
        aligned_segments.append({
            'start': segment['start'],
            'end': segment['end'],
            'speaker': segment['speaker'],
            'text': segment_text
        })
        print(f"[DIARIZATION] Segment {i+1}/{len(merged_segments)}: {segment['speaker']} - {len(segment_words)} words - '{segment_text[:50]}...'")
    
    print(f"[DIARIZATION] Alignment complete: {len(aligned_segments)} segments with text")
    return aligned_segments


def get_diarization_summary(diarization_result: Dict, *args, **kwargs) -> str:
    """
    Genera un resumen legible de la diarización.
    
    Args:
        diarization_result: Resultado de perform_diarization
        *args: Argumentos adicionales opcionales (ignorados para compatibilidad)
        **kwargs: Argumentos keyword adicionales opcionales (ignorados para compatibilidad)
    
    Returns:
        String con resumen de la diarización
    """
    if not diarization_result:
        return "No diarization data available"
    
    summary_parts = []
    summary_parts.append(f"Speaker Diarization Summary:")
    summary_parts.append(f"  Total Speakers: {diarization_result.get('total_speakers', 0)}")
    summary_parts.append(f"  Total Duration: {diarization_result.get('total_duration', 0):.2f} seconds")
    summary_parts.append(f"  Speakers:")
    
    for speaker in diarization_result.get('speakers', []):
        time = diarization_result.get('speaking_time', {}).get(speaker, 0)
        percentage = (time / diarization_result.get('total_duration', 1)) * 100
        summary_parts.append(f"    {speaker}: {time:.2f}s ({percentage:.1f}%)")
    
    return "\n".join(summary_parts)



