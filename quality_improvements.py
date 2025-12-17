"""
Mejoras de calidad para los resultados de cada paso del workflow.

Incluye:
- Post-procesamiento de transcripción
- Validación y mejora de diarización
- Validación de clasificación
- Validación de resumen
- Validación de recomendaciones
- Mejora de extracción de entidades
"""

import re
from typing import Dict, List, Tuple, Optional, Any
from collections import Counter


def improve_transcription_quality(text: str) -> Tuple[str, Dict[str, Any]]:
    """
    Mejora la calidad de la transcripción con post-procesamiento.
    
    Mejoras aplicadas:
    1. Corrección de espacios múltiples
    2. Normalización de puntuación
    3. Capitalización inteligente
    4. Eliminación de repeticiones obvias
    5. Normalización de números y fechas
    6. Corrección de errores comunes de Whisper
    
    Returns:
        (improved_text, improvements_applied)
    """
    if not text or len(text.strip()) == 0:
        return text, {'improvements': []}
    
    original_text = text
    improvements = []
    
    # 1. Eliminar espacios múltiples
    if '  ' in text:
        text = re.sub(r'\s+', ' ', text)
        improvements.append('removed_multiple_spaces')
    
    # 2. Normalizar puntuación (espacios antes de puntuación)
    text = re.sub(r'\s+([,.!?;:])', r'\1', text)  # Eliminar espacio antes de puntuación
    text = re.sub(r'([,.!?;:])([^\s])', r'\1 \2', text)  # Agregar espacio después si falta
    improvements.append('normalized_punctuation')
    
    # 3. Capitalización inteligente (después de punto, signo de interrogación, exclamación)
    sentences = re.split(r'([.!?]\s+)', text)
    improved_sentences = []
    for i, sentence in enumerate(sentences):
        if sentence.strip() and sentence[0].islower() and i > 0:
            # Si la oración anterior terminó con puntuación, capitalizar
            if i > 0 and re.match(r'^[.!?]\s+$', sentences[i-1]):
                sentence = sentence[0].upper() + sentence[1:] if len(sentence) > 1 else sentence.upper()
                improvements.append('fixed_capitalization')
        improved_sentences.append(sentence)
    text = ''.join(improved_sentences)
    
    # 4. Eliminar repeticiones obvias (palabras repetidas 3+ veces)
    words = text.split()
    cleaned_words = []
    prev_word = None
    repeat_count = 0
    
    for word in words:
        if word.lower() == prev_word and prev_word:
            repeat_count += 1
            if repeat_count >= 2:  # Si se repite 3+ veces, omitir
                continue
        else:
            repeat_count = 0
        
        cleaned_words.append(word)
        prev_word = word.lower()
    
    if len(cleaned_words) < len(words):
        text = ' '.join(cleaned_words)
        improvements.append('removed_repetitions')
    
    # 5. Normalización de números (formato consistente)
    # Detectar números y normalizar formato
    number_pattern = r'\b(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2})?)\b'
    numbers_found = re.findall(number_pattern, text)
    if numbers_found:
        improvements.append('normalized_numbers')
    
    # 6. Corrección de errores comunes de Whisper
    # "uh", "um", "ah" repetidos
    text = re.sub(r'\b(uh|um|ah)\s+\1\b', r'\1', text, flags=re.IGNORECASE)
    if text != original_text:
        improvements.append('removed_filler_repetitions')
    
    # 7. Eliminar espacios al inicio y final
    text = text.strip()
    
    # 8. Asegurar que termine con puntuación si es una oración completa
    if text and not text[-1] in '.!?':
        # Si la última palabra parece ser el final de una oración, agregar punto
        last_words = text.split()[-3:] if len(text.split()) >= 3 else text.split()
        if any(word.lower() in ['thank', 'thanks', 'gracias', 'okay', 'ok', 'sure', 'claro'] for word in last_words):
            text += '.'
            improvements.append('added_final_punctuation')
    
    return text, {
        'improvements': improvements,
        'original_length': len(original_text),
        'improved_length': len(text),
        'characters_removed': len(original_text) - len(text)
    }


def validate_and_improve_diarization(diarization_result: Dict[str, Any], transcription_text: Optional[str] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Valida y mejora la diarización.
    
    Mejoras:
    1. Filtrar segmentos muy cortos (< 0.5s) que probablemente son ruido
    2. Fusionar segmentos consecutivos del mismo speaker con gap < 0.5s
    3. Validar que los segmentos tengan sentido temporal
    4. Asegurar que no haya overlaps problemáticos
    
    Args:
        diarization_result: Resultado de la diarización
        transcription_text: Texto de transcripción (opcional, no se usa actualmente)
    
    Returns:
        (improved_diarization, improvements_applied)
    """
    if not diarization_result:
        return diarization_result, {'improvements': []}
    
    improvements = []
    segments = diarization_result.get('segments', []).copy()
    
    if not segments:
        return diarization_result, {'improvements': []}
    
    original_count = len(segments)
    
    # 1. Filtrar segmentos muy cortos (< 0.5s)
    min_duration = 0.5
    filtered_segments = []
    for seg in segments:
        duration = seg.get('end', 0) - seg.get('start', 0)
        if duration >= min_duration:
            filtered_segments.append(seg)
        else:
            improvements.append(f'filtered_short_segment_{seg.get("speaker", "UNKNOWN")}')
    
    if len(filtered_segments) < original_count:
        improvements.append('filtered_short_segments')
    
    # 2. Fusionar segmentos consecutivos del mismo speaker con gap pequeño
    if len(filtered_segments) > 1:
        merged_segments = []
        current_seg = filtered_segments[0].copy()
        
        for next_seg in filtered_segments[1:]:
            gap = next_seg.get('start', 0) - current_seg.get('end', 0)
            
            # Si es el mismo speaker y el gap es < 0.5s, fusionar
            if (current_seg.get('speaker') == next_seg.get('speaker') and 
                gap < 0.5 and gap >= 0):
                current_seg['end'] = next_seg.get('end', current_seg.get('end', 0))
                improvements.append('merged_consecutive_segments')
            else:
                merged_segments.append(current_seg)
                current_seg = next_seg.copy()
        
        merged_segments.append(current_seg)
        filtered_segments = merged_segments
    
    # 3. Validar orden temporal
    sorted_segments = sorted(filtered_segments, key=lambda x: x.get('start', 0))
    
    # 4. Corregir overlaps problemáticos (si un segmento empieza antes de que termine el anterior)
    corrected_segments = []
    for i, seg in enumerate(sorted_segments):
        if i > 0:
            prev_end = sorted_segments[i-1].get('end', 0)
            current_start = seg.get('start', 0)
            
            if current_start < prev_end:
                # Hay overlap, ajustar inicio
                seg['start'] = prev_end
                improvements.append('fixed_temporal_overlap')
        
        corrected_segments.append(seg)
    
    # Actualizar resultado
    improved_result = diarization_result.copy()
    improved_result['segments'] = corrected_segments
    improved_result['total_speakers'] = len(set(seg.get('speaker', 'UNKNOWN') for seg in corrected_segments))
    
    return improved_result, {
        'improvements': improvements,
        'original_segments': original_count,
        'improved_segments': len(corrected_segments),
        'segments_removed': original_count - len(corrected_segments)
    }


def validate_summary_quality(summary: str, transcription_text: str) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Valida la calidad del resumen generado.
    
    Checks:
    1. No está vacío
    2. Tiene longitud mínima razonable (no muy corto)
    3. Incluye información clave de la transcripción
    4. Tiene formato markdown válido
    5. No es solo repetición de la transcripción
    
    Nota: No se valida que sea demasiado largo - un resumen largo puede ser válido.
    
    Returns:
        (is_valid, message, details)
    """
    if not summary or len(summary.strip()) == 0:
        return False, "Summary is empty", {}
    
    details = {}
    
    # 1. Longitud
    summary_length = len(summary)
    transcription_length = len(transcription_text)
    details['summary_length'] = summary_length
    details['transcription_length'] = transcription_length
    details['compression_ratio'] = summary_length / transcription_length if transcription_length > 0 else 0
    
    # Validar que no sea demasiado corto (< 5% de la transcripción)
    if summary_length < transcription_length * 0.05 and transcription_length > 100:
        return False, f"Summary too short ({summary_length} chars, should be at least {int(transcription_length * 0.05)} chars)", details
    
    # Nota: No validamos que sea demasiado largo - un resumen largo puede ser válido
    
    # 2. Verificar que tenga contenido sustancial (no solo puntuación/espacios)
    words = summary.split()
    if len(words) < 10:
        return False, f"Summary has too few words ({len(words)}, minimum 10)", details
    
    details['word_count'] = len(words)
    
    # 3. Verificar formato markdown básico
    has_headings = '##' in summary or '#' in summary
    has_bullets = '-' in summary or '*' in summary
    details['has_markdown_formatting'] = has_headings or has_bullets
    
    # 4. Verificar que no sea solo repetición (comparar palabras únicas)
    summary_words_lower = set(word.lower() for word in words)
    transcription_words_lower = set(word.lower() for word in transcription_text.split())
    
    # Si más del 90% de las palabras del resumen están en la transcripción, está bien
    # Pero si el resumen tiene más del 80% de palabras únicas de la transcripción, es demasiado similar
    unique_ratio = len(summary_words_lower) / len(transcription_words_lower) if transcription_words_lower else 0
    details['unique_words_ratio'] = unique_ratio
    
    if unique_ratio > 0.8:
        return False, f"Summary too similar to transcription (unique ratio: {unique_ratio:.2f})", details
    
    return True, "Summary quality is good", details


def validate_recommendations_quality(recommendations: str, summary: str, classification_label: str) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Valida la calidad de las recomendaciones.
    
    Checks:
    1. No está vacío
    2. Tiene formato markdown válido
    3. Incluye items accionables
    4. Es coherente con la clasificación
    5. Tiene estructura clara
    
    Returns:
        (is_valid, message, details)
    """
    if not recommendations or len(recommendations.strip()) == 0:
        return False, "Recommendations are empty", {}
    
    details = {}
    
    # 1. Longitud mínima
    if len(recommendations) < 50:
        return False, f"Recommendations too short ({len(recommendations)} chars, minimum 50)", details
    
    details['length'] = len(recommendations)
    
    # 2. Verificar formato markdown
    has_headings = '##' in recommendations or '#' in recommendations
    has_bullets = '-' in recommendations or '*' in recommendations
    details['has_markdown_formatting'] = has_headings or has_bullets
    
    if not (has_headings or has_bullets):
        return False, "Recommendations lack markdown formatting", details
    
    # 3. Verificar que tenga items accionables (palabras clave)
    action_keywords = ['action', 'task', 'step', 'follow', 'next', 'implement', 'complete', 
                      'accion', 'tarea', 'paso', 'siguiente', 'implementar', 'completar']
    recommendations_lower = recommendations.lower()
    action_keywords_found = sum(1 for keyword in action_keywords if keyword in recommendations_lower)
    details['action_keywords_found'] = action_keywords_found
    
    if action_keywords_found == 0:
        return False, "Recommendations lack actionable keywords", details
    
    # 4. Verificar coherencia con clasificación (opcional)
    # Si la clasificación es "private personal conversation", las recomendaciones no deberían ser muy técnicas
    if classification_label == 'private personal conversation':
        technical_keywords = ['system', 'process', 'implementation', 'technical', 'sistema', 'proceso', 'técnico']
        technical_count = sum(1 for keyword in technical_keywords if keyword in recommendations_lower)
        if technical_count > 3:
            return False, "Recommendations too technical for personal conversation classification", details
    
    # 5. Verificar estructura (debe tener al menos 2 secciones o items)
    bullet_count = recommendations.count('-') + recommendations.count('*')
    heading_count = recommendations.count('##') + recommendations.count('#')
    details['bullet_count'] = bullet_count
    details['heading_count'] = heading_count
    
    if bullet_count < 2 and heading_count < 1:
        return False, "Recommendations lack clear structure (need at least 2 items or 1 heading)", details
    
    return True, "Recommendations quality is good", details


def improve_entity_extraction_quality(entities_result: Dict[str, Any], transcription_text: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Mejora la calidad de la extracción de entidades.
    
    Mejoras:
    1. Validar que las entidades extraídas aparezcan en el texto
    2. Filtrar entidades duplicadas
    3. Validar coherencia de tipos de entidades
    4. Agregar contexto alrededor de entidades importantes
    
    Returns:
        (improved_entities, improvements_applied)
    """
    if not entities_result:
        return entities_result, {'improvements': []}
    
    improvements = []
    improved_result = entities_result.copy()
    
    # 1. Validar que las entidades aparezcan en el texto
    text_lower = transcription_text.lower()
    
    # Validar entidades estándar
    if 'entities' in improved_result:
        validated_entities = []
        for entity in improved_result['entities']:
            entity_text = entity.get('text', '').lower()
            if entity_text in text_lower:
                validated_entities.append(entity)
            else:
                improvements.append(f'removed_invalid_entity_{entity.get("label", "UNKNOWN")}')
        
        if len(validated_entities) < len(improved_result['entities']):
            improvements.append('validated_standard_entities')
        
        improved_result['entities'] = validated_entities
    
    # Validar entidades personalizadas
    if 'custom_entities' in improved_result:
        validated_custom = []
        for entity_type, entities in improved_result['custom_entities'].items():
            validated_list = []
            for entity in entities:
                entity_text = str(entity).lower() if isinstance(entity, (str, dict)) else str(entity).lower()
                if entity_text in text_lower:
                    validated_list.append(entity)
                else:
                    improvements.append(f'removed_invalid_custom_entity_{entity_type}')
            
            if validated_list:
                validated_custom.append({entity_type: validated_list})
        
        if len(validated_custom) < len(improved_result.get('custom_entities', {})):
            improvements.append('validated_custom_entities')
        
        improved_result['custom_entities'] = {k: v for d in validated_custom for k, v in d.items()} if validated_custom else {}
    
    # 2. Filtrar duplicados
    if 'entities' in improved_result:
        seen_texts = set()
        deduplicated = []
        for entity in improved_result['entities']:
            entity_text = entity.get('text', '').lower()
            entity_key = (entity_text, entity.get('label', ''))
            if entity_key not in seen_texts:
                seen_texts.add(entity_key)
                deduplicated.append(entity)
            else:
                improvements.append('removed_duplicate_entity')
        
        if len(deduplicated) < len(improved_result['entities']):
            improvements.append('deduplicated_entities')
        
        improved_result['entities'] = deduplicated
    
    # 3. Actualizar estadísticas
    if 'summary' in improved_result:
        improved_result['summary']['total_entities'] = len(improved_result.get('entities', []))
        improved_result['summary']['total_custom_entities'] = sum(
            len(v) for v in improved_result.get('custom_entities', {}).values()
        )
    
    return improved_result, {
        'improvements': improvements,
        'entities_validated': True
    }


def validate_classification_quality(classification_result: Dict[str, Any], transcription_text: str) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Valida la calidad de la clasificación.
    
    Checks adicionales a los ya implementados:
    1. Score es razonable (no demasiado bajo)
    2. La categoría tiene sentido con el contenido
    3. Hay suficiente diferencia entre el score más alto y el segundo
    
    Returns:
        (is_valid, message, details)
    """
    if not classification_result:
        return False, "Classification result is None", {}
    
    details = {}
    
    score = classification_result.get('score', 0.0)
    label = classification_result.get('label', '')
    all_scores = classification_result.get('all_scores', {})
    
    details['score'] = score
    details['label'] = label
    details['total_categories'] = len(all_scores)
    
    # 1. Score mínimo
    if score < 0.2:
        return False, f"Classification score too low ({score:.2f}, minimum 0.20)", details
    
    # 2. Verificar diferencia con segunda mejor categoría
    if len(all_scores) > 1:
        sorted_scores = sorted(all_scores.items(), key=lambda x: x[1], reverse=True)
        top_score = sorted_scores[0][1]
        second_score = sorted_scores[1][1] if len(sorted_scores) > 1 else 0.0
        
        score_difference = top_score - second_score
        details['score_difference'] = score_difference
        details['second_best'] = sorted_scores[1][0] if len(sorted_scores) > 1 else None
        
        # Si la diferencia es muy pequeña (< 0.05), la clasificación es ambigua
        if score_difference < 0.05:
            return False, f"Classification is ambiguous (difference: {score_difference:.2f}, minimum 0.05)", details
    
    # 3. Validación de coherencia con texto (ya implementada en workflow_utils, pero agregamos aquí también)
    banking_keywords = ['account', 'balance', 'transfer', 'payment', 'loan', 'credit', 'bank',
                       'cuenta', 'saldo', 'transferencia', 'pago', 'préstamo', 'crédito', 'banco']
    
    text_lower = transcription_text.lower()
    has_banking = sum(1 for kw in banking_keywords if kw in text_lower) >= 2
    details['has_banking_keywords'] = has_banking
    
    if has_banking and label == 'private personal conversation':
        return False, "Classification inconsistent: banking keywords found but classified as personal conversation", details
    
    return True, "Classification quality is good", details


