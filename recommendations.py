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
    options = config.ollama_options.copy()  # Copiar para no modificar el original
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

## Response Format

Your response must have TWO sections:

### Section 1: Priority Items
List the top 3-5 high-priority items with brief explanations of why they're urgent.

### Section 2: Classification
Provide your classification in this exact format:
**Classification:** [exact category name from the list above]
**Confidence:** [High/Medium/Low]
**Reasoning:** [brief explanation of why this category was chosen]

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
    options = config.ollama_options.copy()  # Copiar para no modificar el original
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
        
        # Patrón 1: **Classification:** [label]
        classification_match = re.search(
            r'\*\*Classification:\*\*\s*([^\n*]+)',
            full_response,
            re.IGNORECASE
        )
        
        # Si no se encuentra, buscar sin los asteriscos
        if not classification_match:
            classification_match = re.search(
                r'Classification:\s*([^\n]+)',
                full_response,
                re.IGNORECASE
            )
        
        # Si aún no se encuentra, buscar en la sección "Classification"
        if not classification_match:
            # Buscar después de "## Classification" o "### Classification"
            section_match = re.search(
                r'##?\s*Classification[^\n]*\n(?:[^\n]*\n)*?[:\-]\s*([^\n]+)',
                full_response,
                re.IGNORECASE | re.MULTILINE
            )
            if section_match:
                classification_match = section_match
        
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
            # Limpiar el label (remover asteriscos, corchetes, etc.)
            classification_label = re.sub(r'[*\[\]]', '', classification_label).strip()
            
            # Verificar que la etiqueta esté en la lista de etiquetas válidas
            # Buscar la etiqueta más cercana (case-insensitive)
            classification_label_lower = classification_label.lower()
            matched_label = None
            best_match_score = 0
            
            for label in classification_labels:
                label_lower = label.lower()
                # Coincidencia exacta
                if label_lower == classification_label_lower:
                    matched_label = label
                    break
                # Coincidencia parcial (una contiene a la otra)
                if classification_label_lower in label_lower or label_lower in classification_label_lower:
                    # Calcular score de similitud (longitud de la coincidencia)
                    match_len = min(len(classification_label_lower), len(label_lower))
                    if match_len > best_match_score:
                        best_match_score = match_len
                        matched_label = label
            
            if matched_label:
                ollama_classification = {
                    'label': matched_label,
                    'original_label': classification_label,
                    'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                    'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                    'model_type': 'ollama_llm'
                }
                print(f"[OLLAMA_CLASSIFICATION] Classified as: {matched_label}")
                print(f"[OLLAMA_CLASSIFICATION] Original label from LLM: {classification_label}")
                print(f"[OLLAMA_CLASSIFICATION] Confidence: {ollama_classification['confidence']}")
            else:
                print(f"[OLLAMA_CLASSIFICATION] WARNING: Classification label '{classification_label}' not found in valid labels")
                print(f"[OLLAMA_CLASSIFICATION] Available labels: {classification_labels[:3]}...")
                ollama_classification = {
                    'label': classification_label,
                    'original_label': classification_label,
                    'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                    'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                    'model_type': 'ollama_llm',
                    'warning': 'Label not in standard classification list'
                }
        else:
            print("[OLLAMA_CLASSIFICATION] WARNING: Could not extract classification from Ollama response")
            print("[OLLAMA_CLASSIFICATION] Response preview:", full_response[:500])
        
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
