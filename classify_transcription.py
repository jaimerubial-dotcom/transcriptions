"""
Clasificación zero-shot de transcripciones usando bart-large-mnli.

Este módulo clasifica las transcripciones de audio en categorías predefinidas
usando un modelo de clasificación zero-shot, lo que permite categorizar
sin necesidad de entrenamiento previo.

Este módulo actúa como wrapper que puede usar:
- bart-large-mnli (zero-shot) - por defecto
- FinBERT (fine-tuneado o base) - si se configura

Categorías disponibles:
- account inquiry and balance check
- transaction dispute and investigation
- fraud alert and security incident
- wire transfer and payment processing
- new account opening and KYC documentation
- loan application and credit services
- investment advisory and portfolio management
- card services and ATM issues
- regulatory compliance and documentation
- private personal conversation
"""

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
from pathlib import Path
import sys
import os
from config import get_config

# Asegurar que el directorio del módulo está en sys.path
_module_dir = os.path.dirname(os.path.abspath(__file__))
if _module_dir not in sys.path:
    sys.path.insert(0, _module_dir)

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
    
    Este wrapper selecciona automáticamente el modelo según la configuración:
    - 'zero-shot' o 'bart-mnli': usa bart-large-mnli (zero-shot)
    - 'finbert': usa FinBERT (fine-tuneado si está disponible, sino base)
    
    Args:
        transcription_text (str): Texto de la transcripción a clasificar
        
    Returns:
        dict: Diccionario con la clasificación y scores:
            {
                'label': 'categoria_mas_probable',
                'score': 0.95,
                'all_scores': {
                    'account inquiry': 0.15,
                    'transaction dispute': 0.10,
                    ...
                },
                'confidence': 'high|medium|low',
                'model_type': 'zero-shot' | 'finbert_finetuned' | 'finbert_base'
            }
    """
    if not transcription_text or len(transcription_text.strip()) == 0:
        print("[CLASSIFY] WARNING: Empty transcription, cannot classify")
        return {
            'label': 'unknown',
            'score': 0.0,
            'all_scores': {},
            'confidence': 'low',
            'model_type': 'unknown'
        }
    
    # Obtener configuración para determinar qué modelo usar
    config = _get_config()
    classification_method = config.classification_method.lower()
    
    print(f"[CLASSIFY] Classification method configured: {classification_method}")
    sys.stdout.flush()
    
    # Seleccionar modelo según configuración
    if classification_method in ['finbert', 'finbert_finetuned', 'finbert_base', 'hybrid']:
        # Estrategia híbrida: usar FinBERT para sentimiento + zero-shot para categorías
        use_hybrid = (classification_method == 'hybrid')
        use_finbert_only = (classification_method in ['finbert', 'finbert_finetuned', 'finbert_base'])
        
        finbert_result = None
        sentiment_info = None
        
        # Intentar usar FinBERT para sentimiento (si está disponible)
        if use_hybrid or use_finbert_only:
            print(f"[CLASSIFY] Attempting to import classify_finbert module...")
            print(f"[CLASSIFY] Module directory: {_module_dir}")
            finbert_file = os.path.join(_module_dir, 'classify_finbert.py')
            print(f"[CLASSIFY] Checking if classify_finbert.py exists: {os.path.exists(finbert_file)}")
            sys.stdout.flush()
            try:
                # Intentar importar de forma absoluta primero
                import importlib.util
                spec = importlib.util.spec_from_file_location("classify_finbert", finbert_file)
                if spec is None or spec.loader is None:
                    raise ImportError(f"Could not load spec from {finbert_file}")
                
                classify_finbert_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(classify_finbert_module)
                finbert_classify = classify_finbert_module.classify_transcription
                
                print(f"[CLASSIFY] Successfully loaded classify_finbert from file")
                sys.stdout.flush()
                
                finbert_result = finbert_classify(transcription_text)
                
                # Si FinBERT retorna None (no hay modelo fine-tuneado), hacer fallback
                if finbert_result is None:
                    print("[CLASSIFY] FinBERT fine-tuned model not available")
                    if use_finbert_only:
                        classification_method = 'zero-shot'
                elif finbert_result.get('model_type') == 'finbert_base':
                    # FinBERT base solo da sentimiento, extraerlo
                    sentiment_info = finbert_result.get('sentiment')
                    print(f"[CLASSIFY] FinBERT base provided sentiment: {sentiment_info}")
                    if use_finbert_only:
                        # Si solo queremos FinBERT y es base, retornar el resultado (con unknown label)
                        return finbert_result
                    # Si es híbrido, continuar con zero-shot para categorías
                elif finbert_result.get('model_type') == 'finbert_finetuned':
                    # FinBERT fine-tuneado puede clasificar categorías
                    return finbert_result
                    
            except ImportError as e:
                print(f"[CLASSIFY] WARNING: FinBERT module import failed: {e}")
                if use_finbert_only:
                    classification_method = 'zero-shot'
            except Exception as e:
                print(f"[CLASSIFY] ERROR with FinBERT: {e}")
                if use_finbert_only:
                    classification_method = 'zero-shot'
        
        # Si es híbrido, continuar con zero-shot para categorías (se procesa abajo)
        if use_hybrid:
            print(f"[CLASSIFY] Hybrid mode: Using zero-shot for categories, FinBERT for sentiment")
            if sentiment_info:
                print(f"[CLASSIFY] FinBERT sentiment: {sentiment_info.get('label')} ({sentiment_info.get('score', 0):.2%})")
            sys.stdout.flush()
        elif use_finbert_only and finbert_result and finbert_result.get('model_type') != 'finbert_base':
            # FinBERT fine-tuneado puede clasificar, retornar resultado
            return finbert_result
        elif use_finbert_only:
            # Solo FinBERT pero es base (solo sentimiento), retornar resultado
            return finbert_result
    
    # Usar zero-shot (bart-large-mnli) por defecto, como fallback, o en modo híbrido
    if classification_method in ['zero-shot', 'bart-mnli', 'default', ''] or use_hybrid:
        print(f"[CLASSIFY] Using zero-shot classification (bart-large-mnli)")
        print(f"[CLASSIFY] Classifying transcription (length: {len(transcription_text)} chars)")
        print(f"[CLASSIFY] Transcription preview: {transcription_text[:200]}...")
        sys.stdout.flush()
        
        try:
            # Cargar modelo si no está cargado
            model, tokenizer, pipeline_obj = _load_classifier_model()
            
            candidate_labels = config.classification_labels.copy()
            label_descriptions = config.classification_label_descriptions
            confidence_thresholds = config.classification_confidence_thresholds
            
            print(f"[CLASSIFY] Classifying with {len(candidate_labels)} categories")
            sys.stdout.flush()
            
            # MEJORA: Usar hypothesis_template para mejor precisión en zero-shot
            # BART-MNLI funciona mejor con hipótesis específicas del dominio
            result = pipeline_obj(
                transcription_text,
                candidate_labels=candidate_labels,
                hypothesis_template="This banking conversation is about: {}",
                multi_label=False
            )
            
            # Extraer la etiqueta con mayor score
            label = result['labels'][0]
            score = result['scores'][0]
            
            # Crear diccionario con todos los scores
            all_scores = dict(zip(result['labels'], result['scores']))
            
            # MEJORA: Filtrar "private personal conversation" si hay palabras clave bancarias
            # Palabras clave bancarias comunes
            banking_keywords = [
                'account', 'balance', 'transfer', 'payment', 'transaction', 'deposit', 'withdrawal',
                'loan', 'credit', 'debit', 'card', 'bank', 'banking', 'interest', 'rate',
                'mortgage', 'investment', 'portfolio', 'savings', 'checking', 'statement',
                'fee', 'charge', 'wire', 'swift', 'iban', 'kyc', 'compliance', 'regulatory',
                'fraud', 'security', 'atm', 'app', 'mobile', 'online', 'customer', 'client',
                'service', 'support', 'documentation', 'verification', 'identity',
                # Español
                'cuenta', 'saldo', 'transferencia', 'pago', 'transacción', 'depósito', 'retiro',
                'préstamo', 'crédito', 'débito', 'tarjeta', 'banco', 'bancario', 'interés', 'tasa',
                'hipoteca', 'inversión', 'portafolio', 'ahorro', 'corriente', 'estado',
                'tarifa', 'cargo', 'giro', 'cumplimiento', 'regulatorio', 'fraude', 'seguridad',
                'cajero', 'aplicación', 'móvil', 'cliente', 'servicio', 'soporte', 'documentación'
            ]
            
            text_lower = transcription_text.lower()
            banking_keyword_count = sum(1 for keyword in banking_keywords if keyword in text_lower)
            has_banking_content = banking_keyword_count >= 2  # Al menos 2 palabras clave
            
            # Si tiene contenido bancario pero fue clasificado como "private personal conversation", recalcular
            if has_banking_content and label == 'private personal conversation':
                print(f"[CLASSIFY] WARNING: Text has {banking_keyword_count} banking keywords but classified as 'private personal conversation'")
                print(f"[CLASSIFY] Reclassifying excluding 'private personal conversation'...")
                
                # Excluir "private personal conversation" y encontrar mejor categoría bancaria
                filtered_scores = {k: v for k, v in all_scores.items() if k != 'private personal conversation'}
                
                if filtered_scores:
                    # Encontrar la mejor categoría bancaria
                    best_label = max(filtered_scores.items(), key=lambda x: x[1])
                    label = best_label[0]
                    score = best_label[1]
                    all_scores = filtered_scores
                    
                    print(f"[CLASSIFY] Reclassified as: {label} (score: {score:.4f})")
            
            # Determinar nivel de confianza
            high_threshold = confidence_thresholds.get('high', 0.65)
            medium_threshold = confidence_thresholds.get('medium', 0.45)
            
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
            
            result = {
                'label': label,
                'score': score,
                'all_scores': all_scores,
                'confidence': confidence,
                'description': label_descriptions.get(label, ''),
                'model_type': 'zero-shot'
            }
            
            # Si tenemos información de sentimiento de FinBERT, añadirla
            if sentiment_info:
                result['sentiment'] = sentiment_info
                result['model_type'] = 'hybrid_zero-shot_finbert'
                print(f"[CLASSIFY] Added sentiment analysis from FinBERT: {sentiment_info.get('label')}")
                sys.stdout.flush()
            
            return result
            
        except Exception as e:
            print(f"[CLASSIFY] ERROR during zero-shot classification: {e}")
            import traceback
            traceback.print_exc()
            sys.stdout.flush()
            return {
                'label': 'unknown',
                'score': 0.0,
                'all_scores': {},
                'confidence': 'low',
                'model_type': 'zero-shot',
                'error': str(e)
            }
    
    # Si no se reconoce el método, usar zero-shot
    print(f"[CLASSIFY] WARNING: Unknown classification method '{classification_method}', using zero-shot")
    return classify_transcription(transcription_text)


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
    model_type = classification_result.get('model_type', 'zero-shot')
    sentiment = classification_result.get('sentiment')
    
    summary = f"**Category**: {label}\n"
    summary += f"**Confidence**: {confidence} ({score:.2%})\n"
    summary += f"**Model**: {model_type}\n"
    
    # Si hay información de sentimiento (de FinBERT), añadirla
    if sentiment:
        sentiment_label = sentiment.get('label', 'unknown')
        sentiment_score = sentiment.get('score', 0.0)
        summary += f"**Sentiment** (FinBERT): {sentiment_label} ({sentiment_score:.2%})\n"
        summary += f"  - Positive: {sentiment.get('all_scores', {}).get('positive', 0):.2%}\n"
        summary += f"  - Negative: {sentiment.get('all_scores', {}).get('negative', 0):.2%}\n"
        summary += f"  - Neutral: {sentiment.get('all_scores', {}).get('neutral', 0):.2%}\n"
    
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




