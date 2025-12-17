"""
Módulo para extracción de entidades y conceptos de conversaciones bancarias
Usa SpaCy para extracción de entidades nombradas (NER) en español
Optimizado para conversaciones bancarias y financieras
"""

import os
import sys
from typing import Dict, List, Optional, Any
from collections import defaultdict
import re

# Intentar importar SpaCy
try:
    import spacy
    from spacy import displacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False
    spacy = None
    import warnings
    warnings.warn("spacy no está instalado. Instala con: pip install spacy && python -m spacy download es_core_news_lg")


def load_spacy_model(model_name: str = "es_core_news_lg") -> Optional[Any]:
    """
    Carga el modelo de SpaCy para español.
    
    Args:
        model_name: Nombre del modelo de SpaCy a cargar.
                   Opciones: 'es_core_news_sm', 'es_core_news_md', 'es_core_news_lg'
    
    Returns:
        Modelo de SpaCy cargado o None si hay error
    """
    if not SPACY_AVAILABLE:
        print("[EXTRACT_ENTITIES] ERROR: SpaCy no está disponible")
        return None
    
    try:
        print(f"[EXTRACT_ENTITIES] Loading SpaCy model: {model_name}")
        nlp = spacy.load(model_name)
        print(f"[EXTRACT_ENTITIES] Model loaded successfully")
        return nlp
    except OSError:
        print(f"[EXTRACT_ENTITIES] ERROR: Model '{model_name}' not found.")
        print(f"[EXTRACT_ENTITIES] Please install it with: python -m spacy download {model_name}")
        print(f"[EXTRACT_ENTITIES] Trying with smaller model: es_core_news_sm")
        try:
            nlp = spacy.load("es_core_news_sm")
            print(f"[EXTRACT_ENTITIES] Smaller model loaded successfully")
            return nlp
        except OSError:
            print(f"[EXTRACT_ENTITIES] ERROR: Could not load any Spanish model")
            return None
    except Exception as e:
        print(f"[EXTRACT_ENTITIES] ERROR loading model: {e}")
        return None


# Cache global para el modelo
_nlp_model = None


def get_nlp_model(model_name: str = "es_core_news_lg") -> Optional[Any]:
    """
    Obtiene el modelo de SpaCy (con cache global para evitar recargar).
    
    Args:
        model_name: Nombre del modelo a cargar
    
    Returns:
        Modelo de SpaCy
    """
    global _nlp_model
    if _nlp_model is None:
        _nlp_model = load_spacy_model(model_name)
    return _nlp_model


def extract_money_amounts(text: str) -> List[Dict[str, Any]]:
    """
    Extrae montos de dinero del texto usando expresiones regulares.
    
    Args:
        text: Texto a analizar
    
    Returns:
        Lista de diccionarios con montos encontrados
    """
    amounts = []
    
    # Patrones para montos: $1000, 1000 USD, €500, 500 euros, etc.
    patterns = [
        (r'\$\s*([\d,]+\.?\d*)', 'USD'),
        (r'€\s*([\d,]+\.?\d*)', 'EUR'),
        (r'([\d,]+\.?\d*)\s*(?:dólares|dolares|USD)', 'USD'),
        (r'([\d,]+\.?\d*)\s*(?:euros|EUR)', 'EUR'),
        (r'([\d,]+\.?\d*)\s*(?:pesos|PES)', 'PES'),
        (r'([\d,]+\.?\d*)\s*(?:colones|CRC)', 'CRC'),
    ]
    
    for pattern, currency in patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            amount_str = match.group(1).replace(',', '')
            try:
                amount = float(amount_str)
                amounts.append({
                    'text': match.group(0),
                    'amount': amount,
                    'currency': currency,
                    'start': match.start(),
                    'end': match.end()
                })
            except ValueError:
                continue
    
    return amounts


def extract_account_numbers(text: str) -> List[Dict[str, Any]]:
    """
    Extrae números de cuenta, tarjetas, etc. del texto.
    
    Args:
        text: Texto a analizar
    
    Returns:
        Lista de diccionarios con números encontrados
    """
    account_numbers = []
    
    # Patrones para números de cuenta/tarjeta
    patterns = [
        (r'(?:cuenta|account|tarjeta|card)\s*(?:número|numero|#|nro\.?)?\s*:?\s*([\d\s\-]{10,20})', 'account'),
        (r'[\d\s\-]{13,19}(?=\s|$)', 'card'),  # Números de tarjeta (13-19 dígitos)
        (r'IBAN[:\s]+([A-Z]{2}\d{2}[\dA-Z\s]{10,30})', 'iban'),
        (r'SWIFT[:\s]+([A-Z]{4}[A-Z]{2}[\dA-Z]{2}(?:[\dA-Z]{3})?)', 'swift'),
    ]
    
    for pattern, number_type in patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            number = match.group(1) if len(match.groups()) > 0 else match.group(0)
            # Limpiar espacios
            number = re.sub(r'\s+', '', number)
            if len(number) >= 10:  # Filtrar números muy cortos
                account_numbers.append({
                    'text': match.group(0),
                    'number': number,
                    'type': number_type,
                    'start': match.start(),
                    'end': match.end()
                })
    
    return account_numbers


def extract_financial_products(text: str, doc: Any) -> List[Dict[str, Any]]:
    """
    Extrae productos financieros mencionados en el texto.
    
    Args:
        text: Texto a analizar
        doc: Documento procesado por SpaCy
    
    Returns:
        Lista de productos financieros encontrados
    """
    products = []
    
    # Términos financieros comunes
    financial_terms = [
        'cuenta corriente', 'cuenta de ahorros', 'cuenta de ahorro', 'cuenta corriente',
        'tarjeta de crédito', 'tarjeta de debito', 'tarjeta de débito',
        'préstamo', 'prestamo', 'hipoteca', 'crédito', 'credito',
        'depósito', 'deposito', 'certificado de depósito', 'CD',
        'fondo de inversión', 'fondo mutuo', 'mutual fund',
        'seguro', 'póliza', 'poliza', 'póliza de seguro',
        'plan de pensiones', 'plan de retiro', 'retirement plan',
        'tarjeta prepago', 'cuenta de inversión', 'cuenta de trading'
    ]
    
    text_lower = text.lower()
    for term in financial_terms:
        if term in text_lower:
            # Buscar el contexto alrededor del término
            idx = text_lower.find(term)
            if idx != -1:
                # Buscar palabras relacionadas cerca
                start = max(0, idx - 50)
                end = min(len(text), idx + len(term) + 50)
                context = text[start:end]
                
                products.append({
                    'text': term,
                    'context': context,
                    'start': idx,
                    'end': idx + len(term)
                })
    
    return products


def extract_entities(text: str, model_name: str = "es_core_news_lg", 
                     include_custom: bool = True) -> Dict[str, Any]:
    """
    Extrae entidades nombradas y conceptos del texto usando SpaCy.
    
    Args:
        text: Texto del cual extraer entidades
        model_name: Nombre del modelo de SpaCy a usar
        include_custom: Si True, incluye extracción personalizada de montos, cuentas, etc.
    
    Returns:
        Diccionario con entidades extraídas organizadas por tipo
    """
    if not text or not text.strip():
        return {
            'entities': [],
            'by_type': {},
            'money_amounts': [],
            'account_numbers': [],
            'financial_products': [],
            'summary': {}
        }
    
    result = {
        'entities': [],
        'by_type': defaultdict(list),
        'money_amounts': [],
        'account_numbers': [],
        'financial_products': [],
        'summary': {}
    }
    
    # Cargar modelo de SpaCy
    nlp = get_nlp_model(model_name)
    if nlp is None:
        print("[EXTRACT_ENTITIES] WARNING: Could not load SpaCy model, returning empty results")
        return result
    
    try:
        # Procesar texto con SpaCy
        print(f"[EXTRACT_ENTITIES] Processing text ({len(text)} characters)...")
        doc = nlp(text)
        
        # Extraer entidades nombradas estándar de SpaCy
        for ent in doc.ents:
            entity_info = {
                'text': ent.text,
                'label': ent.label_,
                'label_description': spacy.explain(ent.label_) or ent.label_,
                'start': ent.start_char,
                'end': ent.end_char,
                'confidence': None  # SpaCy no proporciona confianza por defecto
            }
            result['entities'].append(entity_info)
            result['by_type'][ent.label_].append(entity_info)
        
        # Extracción personalizada para dominio bancario
        if include_custom:
            print("[EXTRACT_ENTITIES] Extracting custom financial entities...")
            
            # Montos de dinero
            money_amounts = extract_money_amounts(text)
            result['money_amounts'] = money_amounts
            
            # Números de cuenta/tarjeta
            account_numbers = extract_account_numbers(text)
            result['account_numbers'] = account_numbers
            
            # Productos financieros
            financial_products = extract_financial_products(text, doc)
            result['financial_products'] = financial_products
        
        # Generar resumen estadístico
        result['summary'] = {
            'total_entities': len(result['entities']),
            'entities_by_type': {label: len(entities) for label, entities in result['by_type'].items()},
            'total_money_amounts': len(result['money_amounts']),
            'total_account_numbers': len(result['account_numbers']),
            'total_financial_products': len(result['financial_products']),
            'total_custom_entities': len(result['money_amounts']) + len(result['account_numbers']) + len(result['financial_products'])
        }
        
        print(f"[EXTRACT_ENTITIES] Extraction completed: {result['summary']['total_entities']} standard entities, "
              f"{result['summary']['total_custom_entities']} custom financial entities")
        
    except Exception as e:
        print(f"[EXTRACT_ENTITIES] ERROR during extraction: {e}")
        import traceback
        traceback.print_exc()
    
    return result


def format_entities_summary(entities_result: Dict[str, Any]) -> str:
    """
    Formatea el resultado de extracción de entidades como texto legible.
    
    Args:
        entities_result: Resultado de extract_entities()
    
    Returns:
        Texto formateado con resumen de entidades
    """
    if not entities_result or not entities_result.get('entities'):
        return "No entities extracted."
    
    summary = []
    summary.append("## Extracted Entities Summary\n")
    
    # Resumen estadístico
    summary_stats = entities_result.get('summary', {})
    summary.append(f"**Total Entities Found:** {summary_stats.get('total_entities', 0)}\n")
    summary.append(f"**Custom Financial Entities:** {summary_stats.get('total_custom_entities', 0)}\n")
    summary.append("\n")
    
    # Entidades por tipo
    by_type = entities_result.get('by_type', {})
    if by_type:
        summary.append("### Entities by Type\n")
        for label, entities in sorted(by_type.items()):
            label_desc = entities[0].get('label_description', label) if entities else label
            summary.append(f"- **{label}** ({label_desc}): {len(entities)} found")
            # Mostrar algunos resultados
            examples = [e['text'] for e in entities[:5]]
            if examples:
                summary.append(f"  - Results: {', '.join(examples)}")
            summary.append("")
    
    # Montos de dinero
    money_amounts = entities_result.get('money_amounts', [])
    if money_amounts:
        summary.append("### Money Amounts\n")
        for amount_info in money_amounts[:10]:  # Limitar a 10
            summary.append(f"- {amount_info['text']} ({amount_info['currency']})")
        if len(money_amounts) > 10:
            summary.append(f"- ... and {len(money_amounts) - 10} more")
        summary.append("")
    
    # Números de cuenta
    account_numbers = entities_result.get('account_numbers', [])
    if account_numbers:
        summary.append("### Account/Card Numbers\n")
        summary.append(f"*Found {len(account_numbers)} account/card numbers (masked for privacy)*\n")
        summary.append("")
    
    # Productos financieros
    financial_products = entities_result.get('financial_products', [])
    if financial_products:
        summary.append("### Financial Products Mentioned\n")
        unique_products = list(set([p['text'] for p in financial_products]))
        for product in unique_products[:10]:
            summary.append(f"- {product}")
        if len(unique_products) > 10:
            summary.append(f"- ... and {len(unique_products) - 10} more")
        summary.append("")
    
    return "\n".join(summary)


if __name__ == "__main__":
    # Test básico
    test_text = """
    Buenos días, mi nombre es Juan Pérez y tengo una cuenta corriente número 1234567890.
    Quisiera consultar el saldo de mi cuenta y también transferir $5000 a la cuenta de María González.
    Mi tarjeta de crédito tiene el número 4532-1234-5678-9010.
    También tengo un préstamo hipotecario de €200,000 con ustedes.
    """
    
    print("Testing entity extraction...")
    result = extract_entities(test_text)
    print("\n" + format_entities_summary(result))



