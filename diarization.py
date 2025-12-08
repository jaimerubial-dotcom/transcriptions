"""
Diarización de audio usando resemblyzer o NVIDIA NeMo para segmentación por turnos de hablantes.

Este módulo identifica quién habla y cuándo en una grabación de audio,
proporcionando segmentación por turnos que puede usarse para:
- Mejorar la clasificación (clasificar por turno o por hablante)
- Mejorar la sumarización (resumir por hablante o por turno)
- Análisis de interacciones entre participantes

Métodos soportados:
- resemblyzer: Completamente offline, modelos incluidos en el paquete
- nemo: NVIDIA NeMo (requiere descarga inicial de modelos, luego funciona offline)

IMPORTANTE: Ambos métodos pueden funcionar OFFLINE después de la descarga inicial de modelos.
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

# Intentar importar NVIDIA NeMo
try:
    import nemo.collections.asr as nemo_asr
    from nemo.collections.asr.models import ClusteringDiarizer
    from omegaconf import OmegaConf
    NEMO_AVAILABLE = True
except ImportError:
    NEMO_AVAILABLE = False
    print("[DIARIZATION] WARNING: NVIDIA NeMo not installed. Install with: pip install nemo_toolkit[all]")
    print("[DIARIZATION] NeMo diarization will not be available")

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
        
        # Segmentar audio en ventanas
        print(f"[DIARIZATION] Segmenting audio into windows...")
        sys.stdout.flush()
        segments = _segment_audio(wav, sample_rate, segment_length=1.5, overlap=0.5)
        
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
        
        # Determinar número óptimo de clusters (usando threshold adaptativo)
        # Usar un threshold que agrupe segmentos similares pero separe speakers diferentes
        threshold = np.percentile(linkage_matrix[:, 2], 50)  # Percentil 50 de las distancias
        cluster_labels = fcluster(linkage_matrix, threshold, criterion='distance')
        
        num_speakers = len(np.unique(cluster_labels))
        print(f"[DIARIZATION] Identified {num_speakers} speakers")
        sys.stdout.flush()
        
        # Crear segmentos de diarización
        diarization_segments = []
        speaker_times = {}
        
        for i, (start_time, end_time) in enumerate(segment_times):
            speaker_id = f"SPEAKER_{cluster_labels[i]-1:02d}"
            
            # Inicializar tiempo de habla para este speaker
            if speaker_id not in speaker_times:
                speaker_times[speaker_id] = 0.0
            
            segment_duration = end_time - start_time
            speaker_times[speaker_id] += segment_duration
            
            diarization_segments.append({
                'start': start_time,
                'end': end_time,
                'speaker': speaker_id
            })
        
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


def _perform_diarization_nemo(audio_path: Path, model_path: Optional[str] = None) -> Optional[Dict]:
    """
    Realiza diarización usando NVIDIA NeMo.
    
    Args:
        audio_path: Ruta al archivo de audio
        model_path: Ruta local al modelo NeMo (opcional, si no se proporciona se descarga)
    
    Returns:
        Dict con información de diarización
    """
    print(f"[DIARIZATION] Using NVIDIA NeMo")
    sys.stdout.flush()
    
    if not NEMO_AVAILABLE:
        print("[DIARIZATION] ERROR: NVIDIA NeMo not available. Install with: pip install nemo_toolkit[all]")
        return None
    
    try:
        # Configuración por defecto de NeMo para diarización
        # NeMo usa ClusteringDiarizer que requiere configuración YAML
        # Por simplicidad, usaremos la API programática
        
        print(f"[DIARIZATION] Loading NeMo diarization model...")
        sys.stdout.flush()
        
        # Crear configuración básica para ClusteringDiarizer
        # NeMo requiere un archivo de configuración YAML, pero podemos crearlo dinámicamente
        import tempfile
        import yaml
        
        # Configuración básica de NeMo diarization
        nemo_config = {
            'diarizer': {
                'model_path': model_path or 'nvidia/speakerverification_en_titanet_large',
                'oracle_vad': False,  # Usar VAD automático
                'clustering': {
                    'parameters': {
                        'oracle_num_speakers': False,  # Detectar número de speakers automáticamente
                        'max_num_speakers': 8,
                        'enhanced_count_thres': 40,
                        'max_rp_threshold': 0.25,
                        'sparse_search_volume': 30
                    }
                }
            },
            'manifest_filepath': str(audio_path),
            'out_dir': str(audio_path.parent / 'nemo_diarization_output')
        }
        
        # Crear archivo temporal de configuración
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(nemo_config, f)
            config_path = f.name
        
        try:
            # Cargar configuración
            config = OmegaConf.load(config_path)
            
            # Inicializar diarizer
            print(f"[DIARIZATION] Initializing NeMo ClusteringDiarizer...")
            sys.stdout.flush()
            diarizer = ClusteringDiarizer(cfg=config)
            
            # Realizar diarización
            print(f"[DIARIZATION] Running NeMo diarization...")
            sys.stdout.flush()
            diarizer.diarize()
            
            # Leer resultados
            # NeMo guarda los resultados en un archivo RTTM
            output_dir = Path(nemo_config['out_dir'])
            rttm_file = output_dir / f"{audio_path.stem}.rttm"
            
            if not rttm_file.exists():
                print(f"[DIARIZATION] WARNING: NeMo output file not found: {rttm_file}")
                return None
            
            # Parsear archivo RTTM
            diarization_segments = []
            speaker_times = {}
            
            with open(rttm_file, 'r') as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 8:
                        speaker_id = parts[7]
                        start_time = float(parts[3])
                        duration = float(parts[4])
                        end_time = start_time + duration
                        
                        speaker_label = f"SPEAKER_{speaker_id}"
                        
                        if speaker_label not in speaker_times:
                            speaker_times[speaker_label] = 0.0
                        speaker_times[speaker_label] += duration
                        
                        diarization_segments.append({
                            'start': start_time,
                            'end': end_time,
                            'speaker': speaker_label
                        })
            
            # Obtener lista única de speakers
            unique_speakers = sorted(speaker_times.keys())
            
            # Calcular duración total del audio
            waveform_np, sample_rate = _load_audio_as_tensor(audio_path, target_sr=16000)
            total_duration = len(waveform_np) / sample_rate
            
            result = {
                'segments': diarization_segments,
                'speakers': unique_speakers,
                'total_speakers': len(unique_speakers),
                'total_duration': total_duration,
                'speaking_time': speaker_times
            }
            
            print(f"[DIARIZATION] NeMo diarization complete:")
            print(f"[DIARIZATION]   Total speakers: {len(unique_speakers)}")
            print(f"[DIARIZATION]   Total duration: {total_duration:.2f}s")
            for speaker, time in speaker_times.items():
                print(f"[DIARIZATION]   {speaker}: {time:.2f}s ({time/total_duration*100:.1f}%)")
            sys.stdout.flush()
            
            return result
            
        finally:
            # Limpiar archivo temporal
            try:
                os.unlink(config_path)
            except:
                pass
        
    except Exception as e:
        print(f"[DIARIZATION] ERROR during NeMo diarization: {e}")
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        return None


def perform_diarization(audio_path: str, method: Optional[str] = None) -> Optional[Dict]:
    """
    Realiza diarización de speakers usando el método especificado.
    
    Args:
        audio_path: Ruta al archivo de audio
        method: Método a usar ('resemblyzer' o 'nemo'). Si es None, usa la configuración.
    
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
    
    # Seleccionar método
    if method.lower() == 'resemblyzer':
        return _perform_diarization_resemblyzer(audio_path)
    elif method.lower() == 'nemo':
        config = _get_config()
        model_path = config._config.get('diarization', {}).get('nemo_model_path', None)
        return _perform_diarization_nemo(audio_path, model_path)
    else:
        print(f"[DIARIZATION] ERROR: Unknown diarization method: {method}")
        print(f"[DIARIZATION] Available methods: 'resemblyzer', 'nemo'")
        return None


def align_transcription_with_diarization(transcription_text: str, diarization_result: Dict) -> List[Dict]:
    """
    Alinea la transcripción con los segmentos de diarización.
    
    Divide la transcripción proporcionalmente entre los segmentos basándose
    en la duración de cada segmento.
    
    Args:
        transcription_text: Texto de la transcripción
        diarization_result: Resultado de perform_diarization
    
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
    words = transcription_text.split()
    total_words = len(words)
    print(f"[DIARIZATION] Aligning transcription: {total_words} words across {len(segments)} segments")
    print(f"[DIARIZATION] Total duration: {total_duration}s")
    aligned_segments = []
    word_idx = 0
    
    for i, segment in enumerate(segments):
        start_time = segment.get('start', 0.0)
        end_time = segment.get('end', 0.0)
        duration = end_time - start_time
        
        # Calcular proporción de palabras para este segmento
        if i == len(segments) - 1:
            # Último segmento toma las palabras restantes
            segment_words = words[word_idx:]
        else:
            proportion = duration / total_duration if total_duration > 0 else 1.0 / len(segments)
            num_words = max(1, int(total_words * proportion))
            segment_words = words[word_idx:word_idx + num_words]
            word_idx += num_words
        
        segment_text = ' '.join(segment_words) if segment_words else ''
        aligned_segments.append({
            'start': start_time,
            'end': end_time,
            'speaker': segment.get('speaker', 'UNKNOWN'),
            'text': segment_text
        })
        print(f"[DIARIZATION] Segment {i+1}/{len(segments)}: {segment.get('speaker', 'UNKNOWN')} - {len(segment_words)} words - '{segment_text[:50]}...'")
    
    print(f"[DIARIZATION] Alignment complete: {len(aligned_segments)} segments with text")
    return aligned_segments


def get_diarization_summary(diarization_result: Dict) -> str:
    """
    Genera un resumen legible de la diarización.
    
    Args:
        diarization_result: Resultado de perform_diarization
    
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
