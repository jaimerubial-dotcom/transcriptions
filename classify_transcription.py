"""
Clasificación zero-shot de transcripciones usando bart-large-mnli.

Este módulo clasifica las transcripciones de audio en categorías predefinidas
usando un modelo de clasificación zero-shot, lo que permite categorizar
sin necesidad de entrenamiento previo.

Categorías disponibles:
- activity report
- operational risk
- support
- money transfer
- new client onboarding
- private conversation
"""

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
from pathlib import Path
import sys
from config import get_config

# Configuración global (se carga desde config.py)
_config = None

# Modelo y pipeline globales para evitar recargar en cada llamada
_classifier_model = None
_classifier_tokenizer = None
_classifier_pipeline = None


def _get_config():
    """Obtiene la configuración centralizada"""
    global _config
    if _config is None:
        _config = get_config()
    return _config


def _load_classifier_model():
    """
    Carga el modelo de clasificación zero-shot con lazy loading.
    
    Returns:
        tuple: (model, tokenizer, pipeline)
    """
    global _classifier_model, _classifier_tokenizer, _classifier_pipeline
    
    if _classifier_pipeline is not None:
        return _classifier_model, _classifier_tokenizer, _classifier_pipeline
    
    print("[CLASSIFY] Loading zero-shot classification model...")
    sys.stdout.flush()
    
    # Obtener configuración desde config.py
    config = _get_config()
    model_path = config.classification_model_path
    
    # Verificar que model_path no sea None
    if model_path is None:
        raise ValueError(
            "Classification model path is None. "
            "Please configure models.classification.model_path in config.json"
        )
    
    # Convertir a Path si es string, o asegurar que es Path
    if isinstance(model_path, str):
        model_path = Path(model_path)
    elif not isinstance(model_path, Path):
        raise ValueError(f"Invalid model_path type: {type(model_path)}")
    
    # Convertir a string absoluta para usar con from_pretrained
    model_path_str = str(model_path.resolve())
    
    print(f"[CLASSIFY] Model path (Path object): {model_path}")
    print(f"[CLASSIFY] Model path (string): {model_path_str}")
    print(f"[CLASSIFY] Model path exists: {model_path.exists()}")
    sys.stdout.flush()
    
    # Verificar que el modelo existe
    if not model_path.exists():
        raise FileNotFoundError(
            f"Classification model not found at: {model_path_str}\n"
            f"Please ensure the model is downloaded and available.\n"
            f"Configure the path in config.json under models.classification.model_path"
        )
    
    try:
        # Cargar tokenizer y modelo usando la ruta como string
        print(f"[CLASSIFY] Loading model from: {model_path_str}")
        sys.stdout.flush()
        
        _classifier_tokenizer = AutoTokenizer.from_pretrained(
            model_path_str,  # Usar string absoluta
            local_files_only=True
        )
        
        _classifier_model = AutoModelForSequenceClassification.from_pretrained(
            model_path_str,  # Usar string absoluta
            local_files_only=True
        )
        
        # Mover modelo a GPU si está disponible
        device = "cuda" if torch.cuda.is_available() else "cpu"
        if torch.cuda.is_available():
            print(f"[CLASSIFY] Moving model to GPU: {torch.cuda.current_device()}")
            sys.stdout.flush()
            _classifier_model = _classifier_model.to(device)
            _classifier_model.eval()
        
        # Crear pipeline de clasificación zero-shot
        _classifier_pipeline = pipeline(
            "zero-shot-classification",
            model=_classifier_model,
            tokenizer=_classifier_tokenizer,
            device=0 if torch.cuda.is_available() else -1
        )
        
        print(f"[CLASSIFY] Model loaded successfully on {device}")
        sys.stdout.flush()
        
        return _classifier_model, _classifier_tokenizer, _classifier_pipeline
        
    except Exception as e:
        print(f"[CLASSIFY] ERROR loading model: {e}")
        import traceback
        traceback.print_exc()
        raise


def classify_transcription(transcription_text):
    """
    Clasifica una transcripción en una de las categorías predefinidas.
    
    Args:
        transcription_text (str): Texto de la transcripción a clasificar
        
    Returns:
        dict: Diccionario con la clasificación y scores:
            {
                'label': 'categoria_mas_probable',
                'score': 0.95,
                'all_scores': {
                    'activity report': 0.15,
                    'operational risk': 0.10,
                    ...
                },
                'confidence': 'high|medium|low'
            }
    """
    if not transcription_text or len(transcription_text.strip()) == 0:
        print("[CLASSIFY] WARNING: Empty transcription, cannot classify")
        return {
            'label': 'unknown',
            'score': 0.0,
            'all_scores': {},
            'confidence': 'low'
        }
    
    print(f"[CLASSIFY] Classifying transcription (length: {len(transcription_text)} chars)")
    print(f"[CLASSIFY] Transcription preview: {transcription_text[:200]}...")
    sys.stdout.flush()
    
    try:
        # Cargar modelo si no está cargado
        model, tokenizer, pipeline_obj = _load_classifier_model()
        
        # Obtener configuración desde config.py
        config = _get_config()
        candidate_labels = config.classification_labels.copy()
        label_descriptions = config.classification_label_descriptions
        confidence_thresholds = config.classification_confidence_thresholds
        
        # Para bart-large-mnli, podemos usar las descripciones como hipótesis
        # pero el modelo funciona mejor con etiquetas simples
        # Usaremos las etiquetas directamente y confiaremos en el contexto del texto
        
        print(f"[CLASSIFY] Classifying with {len(candidate_labels)} categories")
        sys.stdout.flush()
        
        # Realizar clasificación zero-shot
        # El modelo devuelve scores para cada etiqueta
        result = pipeline_obj(
            transcription_text,
            candidate_labels=candidate_labels,
            multi_label=False  # Solo una etiqueta por transcripción
        )
        
        # Extraer la etiqueta con mayor score
        label = result['labels'][0]
        score = result['scores'][0]
        
        # Crear diccionario con todos los scores
        all_scores = dict(zip(result['labels'], result['scores']))
        
        # Determinar nivel de confianza usando umbrales de configuración
        high_threshold = confidence_thresholds.get('high', 0.7)
        medium_threshold = confidence_thresholds.get('medium', 0.5)
        
        if score >= high_threshold:
            confidence = 'high'
        elif score >= medium_threshold:
            confidence = 'medium'
        else:
            confidence = 'low'
        
        print(f"[CLASSIFY] Classification result:")
        print(f"[CLASSIFY]   Label: {label}")
        print(f"[CLASSIFY]   Score: {score:.4f}")
        print(f"[CLASSIFY]   Confidence: {confidence}")
        print(f"[CLASSIFY]   All scores: {all_scores}")
        sys.stdout.flush()
        
        return {
            'label': label,
            'score': score,
            'all_scores': all_scores,
            'confidence': confidence,
            'description': label_descriptions.get(label, '')
        }
        
    except Exception as e:
        print(f"[CLASSIFY] ERROR during classification: {e}")
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        # Retornar clasificación por defecto en caso de error
        return {
            'label': 'unknown',
            'score': 0.0,
            'all_scores': {},
            'confidence': 'low',
            'error': str(e)
        }


def get_classification_summary(classification_result):
    """
    Genera un resumen legible de la clasificación.
    
    Args:
        classification_result (dict): Resultado de classify_transcription
        
    Returns:
        str: Resumen formateado de la clasificación
    """
    label = classification_result.get('label', 'unknown')
    score = classification_result.get('score', 0.0)
    confidence = classification_result.get('confidence', 'low')
    description = classification_result.get('description', '')
    
    summary = f"**Category**: {label}\n"
    summary += f"**Confidence**: {confidence} ({score:.2%})\n"
    if description:
        summary += f"**Description**: {description}\n"
    
    # Agregar top 3 scores si hay múltiples categorías
    all_scores = classification_result.get('all_scores', {})
    if len(all_scores) > 1:
        sorted_scores = sorted(all_scores.items(), key=lambda x: x[1], reverse=True)
        summary += f"\n**Top 3 Categories**:\n"
        for i, (cat, scr) in enumerate(sorted_scores[:3], 1):
            summary += f"{i}. {cat}: {scr:.2%}\n"
    
    return summary
