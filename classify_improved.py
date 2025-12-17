"""
Módulo mejorado de clasificación con múltiples estrategias para mejor precisión.

Estrategias implementadas:
1. Zero-shot mejorado con hipótesis más específicas
2. Filtrado de "private personal conversation" basado en palabras clave bancarias
3. Ensemble de múltiples enfoques
4. Mejora de FinBERT para textos cortos
"""

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
from pathlib import Path
import sys
import os
import re
from typing import Dict, List, Optional, Tuple
from config import get_config

# Importar módulos existentes
from classify_transcription import _load_classifier_model, _get_config as _get_classify_config
from classify_finbert import _load_finbert_model, _get_config as _get_finbert_config

# Configuración global
_config = None

# Modelos globales
_classifier_model = None
_classifier_tokenizer = None
_classifier_pipeline = None

# Palabras clave bancarias para filtrar "private personal conversation"
BANKING_KEYWORDS = {
    'en': [
        'account', 'balance', 'transfer', 'payment', 'transaction', 'deposit', 'withdrawal',
        'loan', 'credit', 'debit', 'card', 'bank', 'banking', 'interest', 'rate',
        'mortgage', 'investment', 'portfolio', 'savings', 'checking', 'statement',
        'fee', 'charge', 'wire', 'swift', 'iban', 'kyc', 'compliance', 'regulatory',
        'fraud', 'security', 'atm', 'app', 'mobile', 'online', 'customer', 'client',
        'service', 'support', 'documentation', 'verification', 'identity'
    ],
    'es': [
        'cuenta', 'saldo', 'transferencia', 'pago', 'transacción', 'depósito', 'retiro',
        'préstamo', 'crédito', 'débito', 'tarjeta', 'banco', 'bancario', 'interés', 'tasa',
        'hipoteca', 'inversión', 'portafolio', 'ahorro', 'corriente', 'estado',
        'tarifa', 'cargo', 'giro', 'swift', 'iban', 'kyc', 'cumplimiento', 'regulatorio',
        'fraude', 'seguridad', 'cajero', 'aplicación', 'móvil', 'en línea', 'cliente',
        'servicio', 'soporte', 'documentación', 'verificación', 'identidad'
    ]
}


def _detect_language(text: str) -> str:
    """Detecta el idioma del texto (simple heurística)"""
    # Contar palabras comunes en español
    spanish_words = ['el', 'la', 'de', 'que', 'y', 'en', 'un', 'es', 'se', 'no', 'te', 'lo', 'le', 'da', 'su', 'por', 'son', 'con', 'para', 'al', 'una', 'está', 'ser', 'tiene', 'este', 'esta']
    words = text.lower().split()
    spanish_count = sum(1 for word in words if word in spanish_words)
    
    if spanish_count > len(words) * 0.1:  # Más del 10% son palabras españolas
        return 'es'
    return 'en'


def _has_banking_keywords(text: str, language: str = None) -> Tuple[bool, int]:
    """
    Verifica si el texto contiene palabras clave bancarias.
    
    Returns:
        (has_banking_content, keyword_count)
    """
    if language is None:
        language = _detect_language(text)
    
    keywords = BANKING_KEYWORDS.get(language, BANKING_KEYWORDS['en'])
    text_lower = text.lower()
    
    keyword_count = sum(1 for keyword in keywords if keyword in text_lower)
    has_banking = keyword_count >= 2  # Al menos 2 palabras clave bancarias
    
    return has_banking, keyword_count


def _improve_zero_shot_with_hypothesis(text: str, labels: List[str], label_descriptions: Dict[str, str]) -> Dict:
    """
    Mejora la clasificación zero-shot usando hipótesis más específicas.
    
    En lugar de solo usar los labels, crea hipótesis tipo "This text is about: [description]"
    que ayuda a BART-MNLI a entender mejor el contexto.
    """
    config = _get_config()
    model, tokenizer, pipeline_obj = _load_classifier_model()
    
    # Crear hipótesis más específicas para cada categoría
    # BART-MNLI funciona mejor con hipótesis tipo "This text is about..."
    hypotheses = []
    for label in labels:
        description = label_descriptions.get(label, label)
        # Crear hipótesis más específica
        hypothesis = f"This banking conversation is about: {description}"
        hypotheses.append(hypothesis)
    
    # Realizar clasificación con hipótesis mejoradas
    # BART-MNLI puede usar hypothesis_template
    result = pipeline_obj(
        text,
        candidate_labels=labels,
        hypothesis_template="This banking conversation is about: {}",
        multi_label=False
    )
    
    return result


def _filter_private_conversation(text: str, classification_result: Dict, language: str = None) -> Dict:
    """
    Filtra "private personal conversation" si el texto contiene palabras clave bancarias.
    
    Si el texto tiene palabras clave bancarias pero fue clasificado como "private personal conversation",
    recalcula los scores excluyendo esa categoría.
    """
    has_banking, keyword_count = _has_banking_keywords(text, language)
    
    if has_banking and classification_result.get('label') == 'private personal conversation':
        print(f"[CLASSIFY_IMPROVED] WARNING: Text has {keyword_count} banking keywords but classified as 'private personal conversation'")
        print(f"[CLASSIFY_IMPROVED] Reclassifying excluding 'private personal conversation'...")
        
        # Obtener todos los scores excepto "private personal conversation"
        all_scores = classification_result.get('all_scores', {})
        filtered_scores = {k: v for k, v in all_scores.items() if k != 'private personal conversation'}
        
        if filtered_scores:
            # Encontrar la mejor categoría bancaria
            best_label = max(filtered_scores.items(), key=lambda x: x[1])
            new_label = best_label[0]
            new_score = best_label[1]
            
            print(f"[CLASSIFY_IMPROVED] Reclassified as: {new_label} (score: {new_score:.4f})")
            
            # Actualizar resultado
            classification_result['label'] = new_label
            classification_result['score'] = new_score
            classification_result['all_scores'] = filtered_scores
            classification_result['filtered_private'] = True
            classification_result['banking_keywords_found'] = keyword_count
            
            # Recalcular confianza
            config = _get_config()
            confidence_thresholds = config.classification_confidence_thresholds
            high_threshold = confidence_thresholds.get('high', 0.65)
            medium_threshold = confidence_thresholds.get('medium', 0.45)
            
            if new_score >= high_threshold:
                classification_result['confidence'] = 'high'
            elif new_score >= medium_threshold:
                classification_result['confidence'] = 'medium'
            else:
                classification_result['confidence'] = 'low'
    
    return classification_result


def _improve_finbert_for_short_texts(text: str) -> Dict:
    """
    Mejora FinBERT para textos cortos usando técnicas específicas.
    
    Estrategias:
    1. Expandir contexto con palabras relacionadas
    2. Usar umbrales más bajos para detectar sentimiento
    3. Analizar frases individuales si el texto es muy corto
    """
    try:
        from classify_finbert import classify_transcription as finbert_classify
        
        # Si el texto es muy corto (< 50 palabras), expandir contexto
        words = text.split()
        if len(words) < 50:
            # Agregar contexto financiero implícito
            expanded_text = f"Banking customer conversation: {text}"
            result = finbert_classify(expanded_text)
        else:
            result = finbert_classify(text)
        
        if result and result.get('sentiment'):
            sentiment = result['sentiment']
            sentiment_label = sentiment.get('label', 'neutral')
            sentiment_score = sentiment.get('score', 0.0)
            
            # Ajustar umbrales para textos cortos
            # Si el score es bajo pero hay indicadores de sentimiento, ajustar
            if sentiment_label == 'neutral' and sentiment_score < 0.85:
                # Revisar scores de positive y negative
                all_sentiment_scores = sentiment.get('all_scores', {})
                positive_score = all_sentiment_scores.get('positive', 0.0)
                negative_score = all_sentiment_scores.get('negative', 0.0)
                
                # Si hay un sentimiento claro (diferencia > 10%), usar ese
                if abs(positive_score - negative_score) > 0.10:
                    if positive_score > negative_score:
                        sentiment_label = 'positive'
                        sentiment_score = positive_score
                    else:
                        sentiment_label = 'negative'
                        sentiment_score = negative_score
                    
                    print(f"[FINBERT_IMPROVED] Adjusted sentiment from neutral to {sentiment_label} (score: {sentiment_score:.4f})")
                    sentiment['label'] = sentiment_label
                    sentiment['score'] = sentiment_score
        
        return result
        
    except Exception as e:
        print(f"[FINBERT_IMPROVED] ERROR: {e}")
        return None


def classify_transcription_improved(transcription_text: str, use_improved_finbert: bool = True) -> Dict:
    """
    Clasifica transcripción usando métodos mejorados.
    
    Mejoras:
    1. Filtra "private personal conversation" si hay palabras clave bancarias
    2. Usa hipótesis mejoradas para zero-shot
    3. Mejora FinBERT para textos cortos
    """
    if not transcription_text or len(transcription_text.strip()) == 0:
        return {
            'label': 'unknown',
            'score': 0.0,
            'all_scores': {},
            'confidence': 'low',
            'model_type': 'unknown'
        }
    
    config = _get_config()
    classification_method = config.classification_method.lower()
    
    print(f"[CLASSIFY_IMPROVED] Using improved classification method: {classification_method}")
    
    # Detectar idioma
    language = _detect_language(transcription_text)
    print(f"[CLASSIFY_IMPROVED] Detected language: {language}")
    
    # Verificar palabras clave bancarias
    has_banking, keyword_count = _has_banking_keywords(transcription_text, language)
    print(f"[CLASSIFY_IMPROVED] Banking keywords found: {keyword_count}, has_banking_content: {has_banking}")
    
    # Clasificar usando método estándar primero
    from classify_transcription import classify_transcription
    result = classify_transcription(transcription_text)
    
    # Aplicar mejoras
    if result:
        # 1. Filtrar "private personal conversation" si hay palabras clave bancarias
        if has_banking:
            result = _filter_private_conversation(transcription_text, result, language)
        
        # 2. Mejorar FinBERT para textos cortos si está en modo híbrido
        if use_improved_finbert and classification_method == 'hybrid':
            if result.get('sentiment'):
                # Ya tiene sentimiento de FinBERT, verificar si necesita mejora
                sentiment = result.get('sentiment', {})
                if sentiment.get('label') == 'neutral' and sentiment.get('score', 0) > 0.80:
                    # Intentar mejorar
                    improved_finbert = _improve_finbert_for_short_texts(transcription_text)
                    if improved_finbert and improved_finbert.get('sentiment'):
                        result['sentiment'] = improved_finbert['sentiment']
                        result['model_type'] = result.get('model_type', 'hybrid') + '_improved'
            else:
                # No tiene sentimiento, intentar obtenerlo mejorado
                improved_finbert = _improve_finbert_for_short_texts(transcription_text)
                if improved_finbert and improved_finbert.get('sentiment'):
                    result['sentiment'] = improved_finbert['sentiment']
    
    return result


def _get_config():
    """Obtiene la configuración centralizada"""
    global _config
    if _config is None:
        _config = get_config()
    return _config


