"""
Clasificación de transcripciones usando FinBERT con fine-tuning para categorías bancarias.

FinBERT es un modelo BERT pre-entrenado en textos financieros que puede ser
fine-tuneado para clasificación de texto específica del sector bancario.

Este módulo soporta:
1. Uso directo de FinBERT pre-entrenado (sentimiento financiero)
2. Fine-tuning de FinBERT para nuestras categorías bancarias específicas
3. Clasificación con modelo fine-tuneado
"""

import torch
import torch.nn.functional as F
from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
from pathlib import Path
import sys
import os
from config import get_config

# Configuración global (se carga desde config.py)
_config = None

# Modelo y pipeline globales para evitar recargar en cada llamada
_finbert_model = None
_finbert_tokenizer = None
_finbert_pipeline = None


def _get_config():
    """Obtiene la configuración centralizada"""
    global _config
    if _config is None:
        _config = get_config()
    return _config


def _load_finbert_model():
    """
    Carga el modelo FinBERT con lazy loading.
    
    IMPORTANTE: FinBERT base está entrenado para sentimiento (3 clases),
    no para nuestras categorías bancarias. Por lo tanto, solo se puede usar
    un modelo fine-tuneado con nuestras categorías.
    
    Returns:
        tuple: (model, tokenizer, pipeline, is_finetuned)
    """
    global _finbert_model, _finbert_tokenizer, _finbert_pipeline
    
    config = _get_config()
    finbert_model_path = config.finbert_model_path
    finbert_base_model = config.finbert_base_model
    use_finetuned = config.finbert_use_finetuned
    
    # Verificar si existe modelo fine-tuneado y se debe usar
    model_path_str = None
    is_finetuned = False
    use_local_base = False
    
    if use_finetuned and finbert_model_path and finbert_model_path.exists():
        # Usar modelo fine-tuneado local
        model_path_str = str(finbert_model_path.resolve())
        is_finetuned = True
        print(f"[FINBERT] Loading fine-tuned model from: {model_path_str}")
    elif finbert_model_path and finbert_model_path.exists():
        # Hay una ruta configurada y existe, pero use_finetuned es False
        # Intentar cargar como modelo base local
        model_path_str = str(finbert_model_path.resolve())
        is_finetuned = False
        use_local_base = True
        print(f"[FINBERT] Loading FinBERT base model from local path: {model_path_str}")
        print(f"[FINBERT] WARNING: This is the base model (sentiment only), not fine-tuned for banking categories")
    elif not use_finetuned:
        # Intentar cargar modelo base desde HuggingFace o ruta local alternativa
        # Primero verificar si hay una ruta local para el modelo base
        if finbert_model_path and finbert_model_path.exists():
            model_path_str = str(finbert_model_path.resolve())
            use_local_base = True
            print(f"[FINBERT] Loading FinBERT base model from local path: {model_path_str}")
        else:
            # No hay modelo disponible localmente
            print(f"[FINBERT] WARNING: FinBERT model not found locally")
            if finbert_model_path:
                print(f"[FINBERT] Expected path: {finbert_model_path}")
            print(f"[FINBERT] FinBERT base model is only for sentiment (3 classes), not banking categories")
            print(f"[FINBERT] Cannot use FinBERT without fine-tuning. Falling back to zero-shot.")
            return None, None, None, False
    else:
        # Se requiere fine-tuneado pero no existe
        print(f"[FINBERT] WARNING: Fine-tuned FinBERT model not found")
        if finbert_model_path:
            print(f"[FINBERT] Expected path: {finbert_model_path}")
        print(f"[FINBERT] FinBERT base model is only for sentiment (3 classes), not banking categories")
        print(f"[FINBERT] Cannot use FinBERT without fine-tuning. Falling back to zero-shot.")
        return None, None, None, False
    
    sys.stdout.flush()
    
    # Si ya está cargado y es el mismo modelo, retornar
    if _finbert_pipeline is not None:
        return _finbert_model, _finbert_tokenizer, _finbert_pipeline, is_finetuned
    
    try:
        # Cargar tokenizer
        if is_finetuned or use_local_base:
            # Modelo local (fine-tuneado o base local)
            _finbert_tokenizer = AutoTokenizer.from_pretrained(
                model_path_str,
                local_files_only=True
            )
        else:
            # Modelo desde HuggingFace
            _finbert_tokenizer = AutoTokenizer.from_pretrained(
                model_path_str,
                local_files_only=False
            )
        
        # Cargar modelo
        if is_finetuned or use_local_base:
            # Modelo local (fine-tuneado o base local)
            _finbert_model = AutoModelForSequenceClassification.from_pretrained(
                model_path_str,
                local_files_only=True
            )
        else:
            # Modelo desde HuggingFace
            _finbert_model = AutoModelForSequenceClassification.from_pretrained(
                model_path_str,
                local_files_only=False
            )
        
        # Mover modelo a GPU si está disponible
        device = "cuda" if torch.cuda.is_available() else "cpu"
        if torch.cuda.is_available():
            print(f"[FINBERT] Moving model to GPU: {torch.cuda.current_device()}")
            sys.stdout.flush()
            _finbert_model = _finbert_model.to(device)
            _finbert_model.eval()
        
        # Crear pipeline de clasificación
        _finbert_pipeline = pipeline(
            "text-classification",
            model=_finbert_model,
            tokenizer=_finbert_tokenizer,
            device=0 if torch.cuda.is_available() else -1,
            return_all_scores=True  # Retornar scores de todas las clases
        )
        
        print(f"[FINBERT] Model loaded successfully on {device} (fine-tuned: {is_finetuned})")
        sys.stdout.flush()
        
        return _finbert_model, _finbert_tokenizer, _finbert_pipeline, is_finetuned
        
    except Exception as e:
        print(f"[FINBERT] ERROR loading model: {e}")
        import traceback
        traceback.print_exc()
        raise


def classify_transcription(transcription_text):
    """
    Clasifica una transcripción usando FinBERT (solo fine-tuneado).
    
    IMPORTANTE: Si no hay modelo fine-tuneado disponible, retorna None
    para que el wrapper pueda hacer fallback a zero-shot.
    
    Args:
        transcription_text (str): Texto de la transcripción a clasificar
        
    Returns:
        dict o None: Diccionario con la clasificación si el modelo está disponible,
                     None si no hay modelo fine-tuneado disponible
    """
    if not transcription_text or len(transcription_text.strip()) == 0:
        print("[FINBERT] WARNING: Empty transcription, cannot classify")
        return {
            'label': 'unknown',
            'score': 0.0,
            'all_scores': {},
            'confidence': 'low',
            'model_type': 'finbert_base'
        }
    
    print(f"[FINBERT] Classifying transcription (length: {len(transcription_text)} chars)")
    print(f"[FINBERT] Transcription preview: {transcription_text[:200]}...")
    sys.stdout.flush()
    
    try:
        # Cargar modelo
        model, tokenizer, pipeline_obj, is_finetuned = _load_finbert_model()
        
        # Si no hay modelo disponible, retornar None para fallback
        if model is None or pipeline_obj is None:
            print(f"[FINBERT] No fine-tuned model available, cannot classify")
            return None
        
        config = _get_config()
        labels = config.classification_labels
        confidence_thresholds = config.classification_confidence_thresholds
        
        # Realizar clasificación
        # El pipeline retorna una lista de diccionarios con scores para cada clase
        results = pipeline_obj(transcription_text)
        
        # El pipeline puede retornar una lista anidada [[{...}]] o una lista simple [{...}]
        # Normalizar a lista simple
        if results and isinstance(results, list) and len(results) > 0:
            if isinstance(results[0], list):
                results = results[0]  # Desanidar si está anidado
            elif not isinstance(results[0], dict):
                # Si no es lista de dicts, puede ser formato diferente
                print(f"[FINBERT] WARNING: Unexpected results format: {type(results)}")
                sys.stdout.flush()
        
        # Si es modelo base (sentimiento), los labels serán diferentes
        # Retornar sentimiento como información adicional
        if not is_finetuned:
            # Modelo base: resultados son para sentimiento (positive/negative/neutral)
            # Extraer sentimiento para uso como metadata
            sentiment_scores = {item['label']: item['score'] for item in results}
            best_sentiment = max(results, key=lambda x: x['score'])
            sentiment_label = best_sentiment['label']
            sentiment_score = best_sentiment['score']
            
            # MEJORA: Para textos cortos, ajustar sentimiento si neutral tiene score bajo
            # FinBERT tiende a clasificar textos cortos como neutral incluso cuando hay sentimiento
            text_length = len(transcription_text.split())
            if text_length < 50 and sentiment_label == 'neutral' and sentiment_score < 0.90:
                # Revisar scores de positive y negative
                positive_score = sentiment_scores.get('positive', 0.0)
                negative_score = sentiment_scores.get('negative', 0.0)
                
                # Si hay una diferencia clara (> 15%), usar ese sentimiento
                if abs(positive_score - negative_score) > 0.15:
                    if positive_score > negative_score:
                        sentiment_label = 'positive'
                        sentiment_score = positive_score
                        print(f"[FINBERT] Adjusted sentiment from neutral to positive for short text (positive: {positive_score:.4f} vs negative: {negative_score:.4f})")
                    else:
                        sentiment_label = 'negative'
                        sentiment_score = negative_score
                        print(f"[FINBERT] Adjusted sentiment from neutral to negative for short text (negative: {negative_score:.4f} vs positive: {positive_score:.4f})")
            
            print(f"[FINBERT] Base model sentiment analysis:")
            print(f"[FINBERT]   Text length: {text_length} words")
            print(f"[FINBERT]   Sentiment: {sentiment_label} (score: {sentiment_score:.4f})")
            print(f"[FINBERT]   All sentiment scores: {sentiment_scores}")
            sys.stdout.flush()
            
            # Retornar sentimiento como metadata, pero indicar que no puede clasificar categorías
            return {
                'label': 'unknown',  # No puede clasificar categorías bancarias
                'score': 0.0,
                'all_scores': {},
                'confidence': 'low',
                'model_type': 'finbert_base',
                'sentiment': {
                    'label': sentiment_label,
                    'score': sentiment_score,
                    'all_scores': sentiment_scores
                },
                'description': 'Base FinBERT model provides sentiment only, not banking categories.',
                'warning': 'Base model cannot classify banking categories. Use zero-shot for categories or fine-tune FinBERT.'
            }
        
        # Modelo fine-tuneado: convertir resultados a formato estándar
        # results es una lista de [{'label': 'label1', 'score': 0.5}, ...]
        all_scores = {item['label']: item['score'] for item in results}
        
        # Obtener la etiqueta con mayor score
        best_result = max(results, key=lambda x: x['score'])
        label = best_result['label']
        score = best_result['score']
        
        # Determinar nivel de confianza
        high_threshold = confidence_thresholds.get('high', 0.65)
        medium_threshold = confidence_thresholds.get('medium', 0.45)
        
        if score >= high_threshold:
            confidence = 'high'
        elif score >= medium_threshold:
            confidence = 'medium'
        else:
            confidence = 'low'
        
        print(f"[FINBERT] Classification result:")
        print(f"[FINBERT]   Label: {label}")
        print(f"[FINBERT]   Score: {score:.4f}")
        print(f"[FINBERT]   Confidence: {confidence}")
        print(f"[FINBERT]   Model type: {'fine-tuned' if is_finetuned else 'base'}")
        print(f"[FINBERT]   All scores: {all_scores}")
        sys.stdout.flush()
        
        return {
            'label': label,
            'score': score,
            'all_scores': all_scores,
            'confidence': confidence,
            'model_type': 'finbert_finetuned' if is_finetuned else 'finbert_base',
            'description': config.classification_label_descriptions.get(label, '')
        }
        
    except Exception as e:
        print(f"[FINBERT] ERROR during classification: {e}")
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        return {
            'label': 'unknown',
            'score': 0.0,
            'all_scores': {},
            'confidence': 'low',
            'model_type': 'finbert_base',
            'error': str(e)
        }


def get_classification_summary(classification_result):
    """
    Genera un resumen legible de la clasificación FinBERT.
    
    Args:
        classification_result (dict): Resultado de classify_transcription
        
    Returns:
        str: Resumen formateado de la clasificación
    """
    label = classification_result.get('label', 'unknown')
    score = classification_result.get('score', 0.0)
    confidence = classification_result.get('confidence', 'low')
    model_type = classification_result.get('model_type', 'finbert_base')
    description = classification_result.get('description', '')
    
    summary = f"**Category**: {label}\n"
    summary += f"**Confidence**: {confidence} ({score:.2%})\n"
    summary += f"**Model**: FinBERT ({'Fine-tuned' if 'finetuned' in model_type else 'Base'})\n"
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




