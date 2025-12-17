import os
import requests
import json
from config import get_config

from global_variables import DEFAULT_SUMMARY_MODEL, SUMMARY_MODEL_PATH

def get_next_steps_recommendations(summary):
    """
    Generate actionable recommendations and next steps based on the meeting summary.
    
    Args:
        summary (str): The meeting summary text
        
    Returns:
        str: Formatted recommendations and next steps
    """
    print(f"Generating Recommendations using Ollama")
    print(f"Summary length: {len(summary)}")
    
    prompt = """<|user|>Based on the following meeting summary, provide actionable recommendations and next steps:

======
{summary}
======

You are an expert business consultant. Analyze the meeting summary above and provide:

### Instructions Begin ###
1. **Action Items**: List specific tasks that need to be completed with clear deadlines and responsible parties
2. **Strategic Recommendations**: Suggest improvements or strategic directions based on the meeting content
3. **Follow-up Actions**: Identify what needs to be done to maintain momentum
4. **Risk Mitigation**: Highlight potential challenges and how to address them
5. **Success Metrics**: Define how to measure progress and success

Please structure your response in clear sections with proper markdown formatting:
- Use ## for main section headings
- Use "-" for bullet points
- Use "  -" for sub-bullet points
- Use **bold** for emphasis
- Use proper markdown lists and formatting
### Instructions End ###

Generate comprehensive recommendations and next steps based on the meeting summary above. Format your response in proper markdown.<|end|>
<|assistant|>"""
    
    # Obtener configuración de Ollama desde config.json
    config = get_config()
    url = config.ollama_url
    model = config.ollama_model
    timeout = config.ollama_timeout
    # Manejar caso cuando ollama_options puede ser None
    ollama_options = config.ollama_options
    if ollama_options is None:
        options = {'num_predict': 200, 'stop': ['<|end|>']}
    else:
        options = ollama_options.copy() if hasattr(ollama_options, 'copy') else dict(ollama_options)
    # Para recommendations, usar num_predict más pequeño
    options['num_predict'] = 200
    
    data = {
        "model": model,
        "prompt": prompt.format(summary=summary),
        "stream": False,
        "options": options
    }
    
    print(f"Generating Recommendations")
    print(f"Making request to Ollama at: {url}")
    print(f"Model: {model}")
    try:
        response = requests.post(url, json=data, timeout=timeout)
        print(f"Response status: {response.status_code}")
        response.raise_for_status()
        result = response.json()
        print(f"Finished Generating Recommendations")
        print(f"Response length: {len(result.get('response', ''))}")
        return result["response"]
    except requests.exceptions.Timeout:
        print(f"Error: Request to Ollama timed out after {timeout} seconds")
        return "Error: Request timed out"
    except Exception as e:
        print(f"Error generating recommendations: {e}")
        print(f"Full error details: {str(e)}")
        return "Error generating recommendations"

def get_priority_recommendations(summary):
    """
    Generate high-priority recommendations that should be addressed immediately.
    Also includes classification using the same labels as zero-shot for comparison.
    
    Args:
        summary (str): The meeting summary text
        
    Returns:
        dict: Dictionary with 'priority_items' and 'ollama_classification' keys
    """
    print(f"Generating Priority Recommendations and Classification using Ollama")
    print(f"Summary length: {len(summary)}")
    
    # Obtener etiquetas de clasificación desde config
    config = get_config()
    classification_labels = config.classification_labels
    label_descriptions = config.classification_label_descriptions
    
    # Crear lista de etiquetas con descripciones para el prompt
    labels_text = "\n".join([
        f"- **{label}**: {label_descriptions.get(label, label)}"
        for label in classification_labels
    ])
    
    prompt = """<|user|>Based on the following meeting summary, perform TWO tasks:

======
{summary}
======

## Task 1: Identify High-Priority Items

You are a project manager. From the meeting summary above, identify:

### Instructions for Priority Items ###
1. **Urgent Actions**: Tasks that must be completed within 1-3 days
2. **Critical Decisions**: Important decisions that need to be made quickly
3. **Blockers**: Issues that could prevent progress if not addressed
4. **Dependencies**: Items that other tasks depend on

Focus only on the most critical items that require immediate attention.

## Task 2: Classify the Conversation

Classify this banking conversation into ONE of the following categories. Choose the category that BEST matches the content:

{labels_text}

### Instructions for Classification ###
- Select the SINGLE category that best describes this conversation
- Consider the main topic and purpose of the conversation
- Be specific and accurate
- You MUST use the EXACT category name from the list above (copy it exactly)

## Response Format

Your response must have TWO sections in this EXACT order:

### Section 1: Priority Items
List the top 3-5 high-priority items with brief explanations of why they're urgent.

### Section 2: Classification
You MUST provide your classification in this EXACT format (copy this format exactly):

**Classification:** [paste the EXACT category name from the list above]
**Confidence:** [High/Medium/Low]
**Reasoning:** [brief explanation of why this category was chosen]

IMPORTANT: The classification section MUST appear at the end of your response. Use the EXACT category name from the list provided above.

Please structure your response with proper markdown formatting:
- Use ## for main section headings
- Use ### for subsections
- Use "-" for bullet points
- Use "  -" for sub-bullet points
- Use **bold** for emphasis
- Use proper markdown lists and formatting

Format your complete response in proper markdown.<|end|>
<|assistant|>"""
    
    # Obtener configuración de Ollama desde config.json
    url = config.ollama_url
    model = config.ollama_model
    timeout = config.ollama_timeout
    # Manejar caso cuando ollama_options puede ser None
    ollama_options = config.ollama_options
    if ollama_options is None:
        options = {'num_predict': 300, 'stop': ['<|end|>']}
    else:
        options = ollama_options.copy() if hasattr(ollama_options, 'copy') else dict(ollama_options)
    # Para priority recommendations + classification, usar num_predict más grande
    options['num_predict'] = 300
    
    data = {
        "model": model,
        "prompt": prompt.format(summary=summary, labels_text=labels_text),
        "stream": False,
        "options": options
    }
    
    print(f"Generating Priority Recommendations and Classification")
    print(f"Making request to Ollama at: {url}")
    print(f"Model: {model}")
    try:
        response = requests.post(url, json=data, timeout=timeout)
        print(f"Response status: {response.status_code}")
        response.raise_for_status()
        result = response.json()
        full_response = result.get("response", "")
        print(f"Finished Generating Priority Recommendations and Classification")
        print(f"Response length: {len(full_response)}")
        
        # Parsear la respuesta para extraer clasificación y prioridades
        priority_items_text = full_response
        ollama_classification = None
        
        # Intentar extraer la clasificación de la respuesta
        # Buscar en diferentes formatos posibles
        import re
        
        print(f"[OLLAMA_CLASSIFICATION] Attempting to extract classification from response (length: {len(full_response)})")
        
        # Estrategia 1: Buscar patrón exacto **Classification:** [label]
        classification_match = re.search(
            r'\*\*Classification:\*\*\s*([^\n*]+)',
            full_response,
            re.IGNORECASE
        )
        
        # Estrategia 2: Buscar sin asteriscos
        if not classification_match:
            classification_match = re.search(
                r'Classification:\s*([^\n]+)',
                full_response,
                re.IGNORECASE
            )
        
        # Estrategia 3: Buscar después de "Section 2: Classification" o "### Section 2"
        if not classification_match:
            section_match = re.search(
                r'(?:Section\s*2|###\s*Section\s*2)[^\n]*Classification[^\n]*\n(?:[^\n]*\n)*?[:\-]\s*([^\n]+)',
                full_response,
                re.IGNORECASE | re.MULTILINE
            )
            if section_match:
                classification_match = section_match
        
        # Estrategia 4: Buscar después de "## Classification" o "### Classification"
        if not classification_match:
            section_match = re.search(
                r'##?\s*Classification[^\n]*\n(?:[^\n]*\n)*?[:\-]\s*([^\n]+)',
                full_response,
                re.IGNORECASE | re.MULTILINE
            )
            if section_match:
                classification_match = section_match
        
        # Estrategia 5: Buscar cualquier mención de una etiqueta válida cerca de "Classification"
        if not classification_match:
            # Buscar la palabra "Classification" y luego buscar etiquetas válidas cerca
            classification_context = re.search(
                r'Classification[^\n]{0,200}',
                full_response,
                re.IGNORECASE
            )
            if classification_context:
                context_text = classification_context.group(0).lower()
                # Buscar etiquetas válidas en el contexto
                for label in classification_labels:
                    label_lower = label.lower()
                    # Buscar la etiqueta completa o palabras clave
                    if label_lower in context_text:
                        # Intentar extraer la etiqueta completa del contexto
                        label_match = re.search(
                            re.escape(label_lower),
                            context_text,
                            re.IGNORECASE
                        )
                        if label_match:
                            # Crear un match artificial con la etiqueta encontrada
                            class MatchObj:
                                def __init__(self, label):
                                    self._label = label
                                def group(self, n):
                                    return self._label if n == 1 else None
                            classification_match = MatchObj(label)
                            print(f"[OLLAMA_CLASSIFICATION] Found label '{label}' in classification context")
                            break
        
        # Extraer confidence
        confidence_match = re.search(
            r'\*\*Confidence:\*\*\s*([^\n*]+)',
            full_response,
            re.IGNORECASE
        )
        if not confidence_match:
            confidence_match = re.search(
                r'Confidence:\s*([^\n]+)',
                full_response,
                re.IGNORECASE
            )
        
        # Extraer reasoning
        reasoning_match = re.search(
            r'\*\*Reasoning:\*\*\s*([^\n]+(?:\n(?!\*\*)[^\n]+)*)',
            full_response,
            re.IGNORECASE | re.MULTILINE
        )
        if not reasoning_match:
            reasoning_match = re.search(
                r'Reasoning:\s*([^\n]+(?:\n(?!\*\*)[^\n]+)*)',
                full_response,
                re.IGNORECASE | re.MULTILINE
            )
        
        if classification_match:
            classification_label = classification_match.group(1).strip()
            # Limpiar el label (remover asteriscos, corchetes, comillas, etc.)
            classification_label = re.sub(r'[*\[\]"\']', '', classification_label).strip()
            
            print(f"[OLLAMA_CLASSIFICATION] Extracted label: '{classification_label}'")
            
            # Remover la sección de clasificación del texto de prioridades
            # Remover desde "Section 2: Classification" hasta el final, incluyendo todo el contenido
            priority_items_text = re.sub(
                r'###\s*Section\s*2:\s*Classification.*$',
                '',
                full_response,
                flags=re.IGNORECASE | re.DOTALL
            )
            # Remover también si aparece como "## Section 2: Classification"
            priority_items_text = re.sub(
                r'##\s*Section\s*2:\s*Classification.*$',
                '',
                priority_items_text,
                flags=re.IGNORECASE | re.DOTALL
            )
            # Remover "**Classification:**" y todo lo que sigue
            priority_items_text = re.sub(
                r'\*\*Classification:\*\*.*$',
                '',
                priority_items_text,
                flags=re.IGNORECASE | re.DOTALL
            )
            # Remover "Classification:" sin asteriscos y todo lo que sigue
            priority_items_text = re.sub(
                r'Classification:\s*.*$',
                '',
                priority_items_text,
                flags=re.IGNORECASE | re.DOTALL
            )
            # Remover "**Confidence:**" y "**Reasoning:**" si quedaron
            priority_items_text = re.sub(
                r'\*\*Confidence:\*\*.*$',
                '',
                priority_items_text,
                flags=re.IGNORECASE | re.DOTALL
            )
            priority_items_text = re.sub(
                r'\*\*Reasoning:\*\*.*$',
                '',
                priority_items_text,
                flags=re.IGNORECASE | re.DOTALL
            )
            # Limpiar líneas vacías múltiples y espacios al final
            priority_items_text = re.sub(r'\n{3,}', '\n\n', priority_items_text)
            priority_items_text = priority_items_text.strip()
            
            # Verificar que la etiqueta esté en la lista de etiquetas válidas
            # Buscar la etiqueta más cercana (case-insensitive y fuzzy matching)
            classification_label_lower = classification_label.lower()
            matched_label = None
            best_match_score = 0
            
            # Normalizar etiquetas para comparación (remover guiones, espacios extra, etc.)
            def normalize_label(label):
                return re.sub(r'[-\s]+', ' ', label.lower().strip())
            
            normalized_extracted = normalize_label(classification_label)
            
            for label in classification_labels:
                label_lower = label.lower()
                normalized_label = normalize_label(label)
                
                # Coincidencia exacta (normalizada)
                if normalized_label == normalized_extracted:
                    matched_label = label
                    print(f"[OLLAMA_CLASSIFICATION] Exact match found: {label}")
                    break
                
                # Coincidencia exacta (sin normalizar)
                if label_lower == classification_label_lower:
                    matched_label = label
                    print(f"[OLLAMA_CLASSIFICATION] Exact match (case-insensitive) found: {label}")
                    break
                
                # Coincidencia parcial (una contiene a la otra)
                if classification_label_lower in label_lower or label_lower in classification_label_lower:
                    # Calcular score de similitud (longitud de la coincidencia)
                    match_len = min(len(classification_label_lower), len(label_lower))
                    if match_len > best_match_score:
                        best_match_score = match_len
                        matched_label = label
                
                # Buscar palabras clave importantes (account, loan, card, etc.)
                key_words = ['account', 'loan', 'card', 'payment', 'transfer', 'balance', 
                           'inquiry', 'service', 'complaint', 'fraud', 'regulatory', 
                           'compliance', 'investment', 'mortgage', 'credit']
                extracted_words = set(normalized_extracted.split())
                label_words = set(normalized_label.split())
                common_words = extracted_words.intersection(label_words)
                if len(common_words) >= 2:  # Al menos 2 palabras en común
                    if len(common_words) > best_match_score / 10:  # Mejor match
                        best_match_score = len(common_words) * 10
                        matched_label = label
            
            if matched_label:
                ollama_classification = {
                    'label': matched_label,
                    'original_label': classification_label,
                    'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                    'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                    'model_type': 'ollama_llm'
                }
                print(f"[OLLAMA_CLASSIFICATION] SUCCESS: Classified as: {matched_label}")
                print(f"[OLLAMA_CLASSIFICATION] Original label from LLM: {classification_label}")
                print(f"[OLLAMA_CLASSIFICATION] Confidence: {ollama_classification['confidence']}")
            else:
                print(f"[OLLAMA_CLASSIFICATION] WARNING: Classification label '{classification_label}' not found in valid labels")
                print(f"[OLLAMA_CLASSIFICATION] Available labels: {', '.join(classification_labels[:5])}...")
                # Aún así, guardar la clasificación con advertencia
                ollama_classification = {
                    'label': classification_label,
                    'original_label': classification_label,
                    'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                    'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                    'model_type': 'ollama_llm',
                    'warning': 'Label not in standard classification list'
                }
                print(f"[OLLAMA_CLASSIFICATION] Saved with warning (label not in standard list)")
        else:
            print("[OLLAMA_CLASSIFICATION] WARNING: Could not extract classification from Ollama response")
            print(f"[OLLAMA_CLASSIFICATION] Response preview (first 800 chars):\n{full_response[:800]}")
            print(f"[OLLAMA_CLASSIFICATION] Response preview (last 500 chars):\n...{full_response[-500:]}")
            # Intentar buscar cualquier etiqueta válida en toda la respuesta como último recurso
            response_lower = full_response.lower()
            for label in classification_labels:
                if label.lower() in response_lower:
                    print(f"[OLLAMA_CLASSIFICATION] Found label '{label}' somewhere in response, but not in expected format")
                    # Crear clasificación con la etiqueta encontrada
                    ollama_classification = {
                        'label': label,
                        'original_label': label,
                        'confidence': 'Unknown',
                        'reasoning': 'Label found in response but not in expected format',
                        'model_type': 'ollama_llm',
                        'warning': 'Extracted from response context, not from structured format'
                    }
                    print(f"[OLLAMA_CLASSIFICATION] Created classification from context: {label}")
                    break
        
        # Retornar diccionario con ambos resultados
        return {
            'priority_items': priority_items_text,
            'ollama_classification': ollama_classification
        }
        
    except requests.exceptions.Timeout:
        print(f"Error: Request to Ollama timed out after {timeout} seconds")
        return {
            'priority_items': "Error: Request timed out",
            'ollama_classification': None
        }
    except Exception as e:
        print(f"Error generating priority recommendations: {e}")
        print(f"Full error details: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'priority_items': "Error generating priority recommendations",
            'ollama_classification': None
        } 
