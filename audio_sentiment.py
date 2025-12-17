"""
Análisis de sentimiento desde audio directamente usando modelos de audio-to-emotion.

Este módulo analiza el sentimiento desde las características prosódicas del audio
(tono, velocidad, energía, etc.) en lugar de solo desde el texto transcrito.

Opciones disponibles:
1. wav2vec2-large (Facebook) - Modelo pre-entrenado para reconocimiento de emociones
2. emotion2vec - Modelo especializado en emociones desde audio
3. Análisis prosódico tradicional (pitch, tempo, energy) + ML classifier
"""

import torch
import torchaudio
import numpy as np
from pathlib import Path
import sys
import os
from typing import Dict, Optional, Tuple
from config import get_config

# Modelos globales para evitar recargar
_audio_sentiment_model = None
_audio_sentiment_processor = None
_audio_sentiment_device = None


def _get_device():
    """Obtiene el dispositivo (GPU/CPU) para procesamiento"""
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


def _load_audio_sentiment_model():
    """
    Carga el modelo de análisis de sentimiento desde audio.
    
    Usa wav2vec2-large con fine-tuning para emociones, o emotion2vec si está disponible.
    
    Returns:
        tuple: (model, processor, device) o (None, None, None) si no está disponible
    """
    global _audio_sentiment_model, _audio_sentiment_processor, _audio_sentiment_device
    
    if _audio_sentiment_model is not None:
        return _audio_sentiment_model, _audio_sentiment_processor, _audio_sentiment_device
    
    config = get_config()
    device = _get_device()
    
    try:
        # Intentar cargar wav2vec2-large con fine-tuning para emociones
        # Alternativa: usar un modelo pre-entrenado de HuggingFace para audio emotion
        from transformers import Wav2Vec2ForSequenceClassification, Wav2Vec2Processor
        
        # Modelo recomendado: facebook/wav2vec2-large-960h-lv60-self
        # O usar un modelo fine-tuneado para emociones si está disponible
        model_name = "facebook/wav2vec2-large-960h-lv60-self"
        
        print(f"[AUDIO_SENTIMENT] Loading audio sentiment model: {model_name}")
        print(f"[AUDIO_SENTIMENT] Device: {device}")
        
        # Cargar processor
        _audio_sentiment_processor = Wav2Vec2Processor.from_pretrained(model_name)
        
        # Para sentimiento, necesitaríamos un modelo fine-tuneado
        # Por ahora, usamos el modelo base y extraemos features para análisis prosódico
        # En producción, usar un modelo fine-tuneado para emociones
        
        print("[AUDIO_SENTIMENT] WARNING: Using base wav2vec2 model. For production, use a fine-tuned emotion model.")
        print("[AUDIO_SENTIMENT] Falling back to prosodic feature extraction...")
        
        _audio_sentiment_model = None  # Usaremos análisis prosódico en su lugar
        _audio_sentiment_processor = None
        _audio_sentiment_device = device
        
        return None, None, device
        
    except ImportError:
        print("[AUDIO_SENTIMENT] WARNING: transformers not available, using prosodic analysis only")
        return None, None, device
    except Exception as e:
        print(f"[AUDIO_SENTIMENT] ERROR loading model: {e}")
        import traceback
        traceback.print_exc()
        return None, None, device


def extract_prosodic_features(audio_path: str, sample_rate: int = 16000, max_duration: float = 60.0) -> Dict[str, float]:
    """
    Extrae características prosódicas del audio para análisis de sentimiento.
    
    OPTIMIZADO: Usa muestreo y procesamiento eficiente para audios largos.
    
    Features extraídas:
    - Pitch (F0): Tono fundamental
    - Energy: Energía del audio
    - Tempo: Velocidad del habla
    - Spectral features: Características espectrales
    
    Args:
        audio_path: Ruta al archivo de audio
        sample_rate: Sample rate objetivo (default 16000)
        max_duration: Duración máxima a procesar en segundos (default 60s para velocidad)
        
    Returns:
        dict: Diccionario con features prosódicas
    """
    try:
        import time
        start_time = time.time()
        
        # Cargar audio
        waveform, orig_sr = torchaudio.load(audio_path)
        
        # Resamplear si es necesario
        if orig_sr != sample_rate:
            resampler = torchaudio.transforms.Resample(orig_sr, sample_rate)
            waveform = resampler(waveform)
        
        # Convertir a mono si es estéreo
        if waveform.shape[0] > 1:
            waveform = torch.mean(waveform, dim=0, keepdim=True)
        
        # Convertir a numpy para análisis
        audio_np = waveform.squeeze().numpy()
        duration = len(audio_np) / sample_rate
        
        # OPTIMIZACIÓN: Limitar procesamiento a max_duration segundos
        # Para audios largos, usar una muestra representativa
        max_samples = int(sample_rate * max_duration)
        if len(audio_np) > max_samples:
            # Usar una ventana central del audio (más representativa)
            start_idx = (len(audio_np) - max_samples) // 2
            audio_np = audio_np[start_idx:start_idx + max_samples]
            print(f"[AUDIO_SENTIMENT] Audio duration {duration:.1f}s > {max_duration}s, using {max_duration}s sample for analysis")
        
        # 1. Energy (RMS) - vectorizado
        energy = np.sqrt(np.mean(audio_np ** 2))
        
        # 2. Zero Crossing Rate (ZCR) - vectorizado
        zcr = np.mean(np.abs(np.diff(np.sign(audio_np)))) / 2
        
        # OPTIMIZACIÓN: Usar FFT solo en una ventana representativa para spectral features
        # Usar ventana de 2 segundos para análisis espectral (suficiente para características globales)
        spectral_window = min(int(sample_rate * 2.0), len(audio_np))
        spectral_audio = audio_np[:spectral_window]
        
        # 3. Spectral Centroid - "brillantez" del sonido
        fft = np.fft.rfft(spectral_audio)  # rfft es más rápido (solo frecuencias positivas)
        magnitude = np.abs(fft)
        frequencies = np.fft.rfftfreq(len(spectral_audio), 1/sample_rate)
        spectral_centroid = np.sum(frequencies * magnitude) / np.sum(magnitude) if np.sum(magnitude) > 0 else 0
        
        # 4. Spectral Rolloff - frecuencia donde se concentra la energía
        cumsum_magnitude = np.cumsum(magnitude)
        rolloff_threshold = 0.85 * cumsum_magnitude[-1]
        rolloff_idx = np.where(cumsum_magnitude >= rolloff_threshold)[0]
        spectral_rolloff = frequencies[rolloff_idx[0]] if len(rolloff_idx) > 0 else 0
        
        # 5. Pitch (F0) - OPTIMIZADO: usar método de dominio frecuencial (más rápido)
        def estimate_pitch_fast(audio, sr, min_pitch=80, max_pitch=400, window_size=1.0):
            """
            Estima el pitch usando FFT (método de dominio frecuencial, mucho más rápido).
            Usa una ventana corta para velocidad.
            """
            # Usar solo una ventana de window_size segundos
            window_samples = min(int(sr * window_size), len(audio))
            audio_window = audio[:window_samples]
            
            # Normalizar
            audio_window = audio_window - np.mean(audio_window)
            std = np.std(audio_window)
            if std < 1e-8:
                return 0
            audio_window = audio_window / std
            
            # OPTIMIZACIÓN: Usar FFT para encontrar pitch (mucho más rápido que autocorrelación)
            # Aplicar ventana de Hann para reducir aliasing
            window = np.hanning(len(audio_window))
            audio_windowed = audio_window * window
            
            # FFT
            fft = np.fft.rfft(audio_windowed)
            magnitude = np.abs(fft)
            frequencies = np.fft.rfftfreq(len(audio_windowed), 1/sr)
            
            # Buscar el pico más fuerte en el rango de pitch humano
            min_freq_idx = np.argmax(frequencies >= min_pitch)
            max_freq_idx = np.argmax(frequencies >= max_pitch)
            
            if max_freq_idx == 0:
                max_freq_idx = len(frequencies)
            
            if min_freq_idx < max_freq_idx:
                pitch_range = magnitude[min_freq_idx:max_freq_idx]
                freq_range = frequencies[min_freq_idx:max_freq_idx]
                
                if len(pitch_range) > 0:
                    # Encontrar el pico más fuerte
                    peak_idx = np.argmax(pitch_range)
                    pitch = freq_range[peak_idx]
                    return pitch
            
            return 0
        
        pitch = estimate_pitch_fast(audio_np, sample_rate)
        
        # 6. Tempo (palabras por segundo aproximado) - OPTIMIZADO: vectorizado
        frame_length = int(sample_rate * 0.025)  # 25ms frames
        hop_length = int(sample_rate * 0.010)    # 10ms hop
        
        # OPTIMIZACIÓN: Usar vectorización en lugar de loop
        num_frames = (len(audio_np) - frame_length) // hop_length + 1
        frame_indices = np.arange(num_frames) * hop_length
        
        # Calcular energía de frames de forma vectorizada
        frames = []
        for idx in frame_indices:
            if idx + frame_length <= len(audio_np):
                frame = audio_np[idx:idx + frame_length]
                frame_energy = np.sqrt(np.mean(frame ** 2))
                frames.append(frame_energy)
        
        frames = np.array(frames) if frames else np.array([0.0])
        
        # Detectar pausas (frames con energía baja) - vectorizado
        energy_threshold = np.percentile(frames, 30)
        speech_frames = frames[frames > energy_threshold]
        speech_ratio = len(speech_frames) / len(frames) if len(frames) > 0 else 0
        
        # Estimar palabras por segundo (aproximado)
        # Asumiendo ~2 sílabas por palabra y ~5 sílabas por segundo en habla normal
        estimated_tempo = speech_ratio * 2.5  # palabras por segundo aproximado
        
        elapsed = time.time() - start_time
        print(f"[AUDIO_SENTIMENT] Feature extraction completed in {elapsed:.2f}s")
        
        features = {
            'energy': float(energy),
            'zcr': float(zcr),
            'spectral_centroid': float(spectral_centroid),
            'spectral_rolloff': float(spectral_rolloff),
            'pitch_mean': float(pitch),
            'tempo': float(estimated_tempo),
            'speech_ratio': float(speech_ratio),
            'duration': float(duration)
        }
        
        print(f"[AUDIO_SENTIMENT] Prosodic features extracted:")
        print(f"  - Energy: {energy:.4f}")
        print(f"  - Pitch: {pitch:.2f} Hz")
        print(f"  - Tempo: {estimated_tempo:.2f} words/sec")
        print(f"  - Speech ratio: {speech_ratio:.2%}")
        
        return features
        
    except Exception as e:
        print(f"[AUDIO_SENTIMENT] ERROR extracting prosodic features: {e}")
        import traceback
        traceback.print_exc()
        return {}


def classify_audio_sentiment_from_prosody(prosodic_features: Dict[str, float]) -> Dict[str, any]:
    """
    Clasifica el sentimiento basándose en características prosódicas.
    
    Usa reglas heurísticas basadas en investigación en prosodia y emociones:
    - Alta energía + alto pitch = positivo/excitado
    - Baja energía + bajo pitch = negativo/triste
    - Alta velocidad = ansiedad/urgencia
    - Baja velocidad = calma/negativo
    
    Args:
        prosodic_features: Diccionario con features prosódicas
        
    Returns:
        dict: Resultado de clasificación de sentimiento
    """
    if not prosodic_features:
        return {
            'label': 'neutral',
            'score': 0.5,
            'confidence': 'low',
            'method': 'prosodic_analysis',
            'error': 'No prosodic features available'
        }
    
    energy = prosodic_features.get('energy', 0.0)
    pitch = prosodic_features.get('pitch_mean', 0.0)
    tempo = prosodic_features.get('tempo', 0.0)
    speech_ratio = prosodic_features.get('speech_ratio', 0.0)
    
    # Normalizar features (valores típicos)
    # Energy: 0.01-0.5 (normalizado)
    # Pitch: 80-400 Hz (normalizado a 0-1)
    # Tempo: 1-5 palabras/seg (normalizado a 0-1)
    
    energy_norm = min(energy * 2, 1.0)  # Asumiendo energía típica ~0.5
    pitch_norm = (pitch - 80) / 320 if pitch > 0 else 0.5  # Normalizar 80-400 Hz
    tempo_norm = min(tempo / 5.0, 1.0)  # Normalizar 0-5 palabras/seg
    
    # Scores para cada sentimiento
    positive_score = 0.0
    negative_score = 0.0
    neutral_score = 0.0
    
    # Reglas heurísticas basadas en investigación
    
    # POSITIVO: Alta energía + alto pitch + buen tempo
    if energy_norm > 0.4 and pitch_norm > 0.4:
        positive_score += 0.4
    if tempo_norm > 0.5 and tempo_norm < 0.8:  # Tempo moderado-alto
        positive_score += 0.3
    if speech_ratio > 0.7:  # Habla continua
        positive_score += 0.3
    
    # NEGATIVO: Baja energía + bajo pitch
    if energy_norm < 0.3 and pitch_norm < 0.4:
        negative_score += 0.4
    if tempo_norm < 0.3:  # Habla lenta
        negative_score += 0.3
    if speech_ratio < 0.5:  # Muchas pausas
        negative_score += 0.3
    
    # NEUTRAL: Valores intermedios
    if 0.3 <= energy_norm <= 0.6 and 0.3 <= pitch_norm <= 0.6:
        neutral_score += 0.4
    if 0.4 <= tempo_norm <= 0.7:
        neutral_score += 0.3
    if 0.5 <= speech_ratio <= 0.8:
        neutral_score += 0.3
    
    # Normalizar scores
    total = positive_score + negative_score + neutral_score
    if total > 0:
        positive_score /= total
        negative_score /= total
        neutral_score /= total
    else:
        # Default a neutral si no hay información
        neutral_score = 1.0
    
    # Determinar label y score
    scores = {
        'positive': positive_score,
        'negative': negative_score,
        'neutral': neutral_score
    }
    
    best_label = max(scores, key=scores.get)
    best_score = scores[best_label]
    
    # Determinar confianza
    if best_score > 0.6:
        confidence = 'high'
    elif best_score > 0.4:
        confidence = 'medium'
    else:
        confidence = 'low'
    
    result = {
        'label': best_label,
        'score': best_score,
        'all_scores': scores,
        'confidence': confidence,
        'method': 'prosodic_analysis',
        'prosodic_features': {
            'energy': energy,
            'pitch': pitch,
            'tempo': tempo,
            'speech_ratio': speech_ratio
        }
    }
    
    print(f"[AUDIO_SENTIMENT] Prosodic sentiment analysis:")
    print(f"  - Label: {best_label}")
    print(f"  - Score: {best_score:.4f}")
    print(f"  - Confidence: {confidence}")
    print(f"  - Scores: {scores}")
    
    return result


def analyze_audio_sentiment(audio_path: str) -> Optional[Dict[str, any]]:
    """
    Analiza el sentimiento directamente desde el audio.
    
    Combina:
    1. Extracción de características prosódicas
    2. Clasificación basada en prosodia
    
    Args:
        audio_path: Ruta al archivo de audio
        
    Returns:
        dict: Resultado de análisis de sentimiento desde audio, o None si falla
    """
    if not os.path.exists(audio_path):
        print(f"[AUDIO_SENTIMENT] ERROR: Audio file not found: {audio_path}")
        return None
    
    print(f"[AUDIO_SENTIMENT] Analyzing sentiment from audio: {audio_path}")
    
    try:
        # Extraer características prosódicas
        prosodic_features = extract_prosodic_features(audio_path)
        
        if not prosodic_features:
            print("[AUDIO_SENTIMENT] WARNING: Could not extract prosodic features")
            return None
        
        # Clasificar sentimiento desde prosodia
        sentiment_result = classify_audio_sentiment_from_prosody(prosodic_features)
        
        return sentiment_result
        
    except Exception as e:
        print(f"[AUDIO_SENTIMENT] ERROR analyzing audio sentiment: {e}")
        import traceback
        traceback.print_exc()
        return None


def combine_text_and_audio_sentiment(
    text_sentiment: Optional[Dict[str, any]],
    audio_sentiment: Optional[Dict[str, any]],
    text_weight: float = 0.5,
    audio_weight: float = 0.5
) -> Dict[str, any]:
    """
    Combina análisis de sentimiento desde texto y audio.
    
    Args:
        text_sentiment: Resultado de FinBERT (análisis de texto)
        audio_sentiment: Resultado de análisis prosódico (análisis de audio)
        text_weight: Peso para sentimiento de texto (default 0.5)
        audio_weight: Peso para sentimiento de audio (default 0.5)
        
    Returns:
        dict: Sentimiento combinado
    """
    # Normalizar pesos
    total_weight = text_weight + audio_weight
    if total_weight > 0:
        text_weight /= total_weight
        audio_weight /= total_weight
    else:
        text_weight = 0.5
        audio_weight = 0.5
    
    # Si solo hay uno, retornarlo
    if text_sentiment and not audio_sentiment:
        return {
            **text_sentiment,
            'method': 'text_only',
            'source': 'finbert'
        }
    
    if audio_sentiment and not text_sentiment:
        return {
            **audio_sentiment,
            'method': 'audio_only',
            'source': 'prosodic_analysis'
        }
    
    # Si no hay ninguno
    if not text_sentiment and not audio_sentiment:
        return {
            'label': 'neutral',
            'score': 0.5,
            'confidence': 'low',
            'method': 'none',
            'all_scores': {'positive': 0.33, 'negative': 0.33, 'neutral': 0.34}
        }
    
    # Combinar ambos
    text_scores = text_sentiment.get('all_scores', {})
    audio_scores = audio_sentiment.get('all_scores', {})
    
    # Normalizar scores a formato común (positive, negative, neutral)
    def normalize_scores(scores_dict):
        """Normaliza scores a formato estándar"""
        normalized = {'positive': 0.0, 'negative': 0.0, 'neutral': 0.0}
        
        for key, value in scores_dict.items():
            key_lower = key.lower()
            if 'positive' in key_lower or 'pos' in key_lower:
                normalized['positive'] = value
            elif 'negative' in key_lower or 'neg' in key_lower:
                normalized['negative'] = value
            elif 'neutral' in key_lower or 'neu' in key_lower:
                normalized['neutral'] = value
        
        # Si no hay scores, distribuir uniformemente
        if sum(normalized.values()) == 0:
            normalized = {'positive': 0.33, 'negative': 0.33, 'neutral': 0.34}
        
        return normalized
    
    text_norm = normalize_scores(text_scores)
    audio_norm = normalize_scores(audio_scores)
    
    # Combinar scores ponderados
    combined_scores = {
        'positive': text_norm['positive'] * text_weight + audio_norm['positive'] * audio_weight,
        'negative': text_norm['negative'] * text_weight + audio_norm['negative'] * audio_weight,
        'neutral': text_norm['neutral'] * text_weight + audio_norm['neutral'] * audio_weight
    }
    
    # Normalizar
    total = sum(combined_scores.values())
    if total > 0:
        combined_scores = {k: v / total for k, v in combined_scores.items()}
    
    # Determinar label y score
    best_label = max(combined_scores, key=combined_scores.get)
    best_score = combined_scores[best_label]
    
    # Determinar confianza
    if best_score > 0.6:
        confidence = 'high'
    elif best_score > 0.4:
        confidence = 'medium'
    else:
        confidence = 'low'
    
    result = {
        'label': best_label,
        'score': best_score,
        'all_scores': combined_scores,
        'confidence': confidence,
        'method': 'hybrid_text_audio',
        'text_sentiment': text_sentiment,
        'audio_sentiment': audio_sentiment,
        'weights': {
            'text': text_weight,
            'audio': audio_weight
        }
    }
    
    print(f"[AUDIO_SENTIMENT] Combined sentiment (text + audio):")
    print(f"  - Label: {best_label}")
    print(f"  - Score: {best_score:.4f}")
    print(f"  - Confidence: {confidence}")
    print(f"  - Text weight: {text_weight:.2f}, Audio weight: {audio_weight:.2f}")
    
    return result

