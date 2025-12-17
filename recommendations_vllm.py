import os
import requests
import json
import logging
import re
from typing import Optional, Dict
from config import get_config

logger = logging.getLogger(__name__)

def get_next_steps_recommendations_vllm(summary: str, bearer_token: Optional[str] = None) -> str:
    """
    Generate actionable recommendations and next steps using vLLM.
    
    Args:
        summary (str): The meeting summary text
        bearer_token (str, optional): Token Bearer para autenticación OAuth2
        
    Returns:
        str: Formatted recommendations and next steps
    """
    logger.info(f"Generating Recommendations using vLLM")
    logger.info(f"Summary length: {len(summary)}")
    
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
    
    # Obtener configuración de vLLM
    vllm_url = os.getenv('VLLM_API_URL', None)
    if not vllm_url:
        try:
            config = get_config()
            vllm_url = getattr(config, 'vllm_url', None)
        except:
            pass
    
    if not vllm_url:
        vllm_url = os.getenv('VLLM_API_URL', 'http://localhost:8000/v1/chat/completions')
    
    vllm_model = os.getenv('VLLM_MODEL', getattr(config, 'vllm_model', 'Llama-3.3-70B-Instruct-FP8') if hasattr(config, 'vllm_model') else 'Llama-3.3-70B-Instruct-FP8')
    vllm_timeout = int(os.getenv('VLLM_TIMEOUT', getattr(config, 'vllm_timeout', 300) if hasattr(config, 'vllm_timeout') else 300))
    
    # Asegurar que la URL tenga el endpoint correcto
    if '/v1/chat/completions' not in vllm_url:
        vllm_url = vllm_url.rstrip('/') + '/v1/chat/completions'
    
    data = {
        "model": vllm_model,
        "messages": [
            {"role": "user", "content": prompt.format(summary=summary)}
        ],
        "max_tokens": 1000,  # Menor que summary para recommendations
        "temperature": 0.2,
        "stream": False
    }
    
    headers = {'Content-Type': 'application/json'}
    if bearer_token and ('/vllm/' in vllm_url or vllm_url.startswith('https://')):
        headers['Authorization'] = f'Bearer {bearer_token}'
    
    verify_ssl = True
    if vllm_url.startswith('https://127.0.0.1') or vllm_url.startswith('https://localhost'):
        verify_ssl = False
    
    logger.info(f"Making request to vLLM at: {vllm_url}")
    logger.info(f"Model: {vllm_model}")
    
    try:
        response = requests.post(vllm_url, json=data, headers=headers, timeout=vllm_timeout, verify=verify_ssl)
        logger.info(f"Response status: {response.status_code}")
        response.raise_for_status()
        result = response.json()
        
        content = None
        if 'choices' in result and len(result['choices']) > 0:
            choice = result['choices'][0]
            if 'message' in choice:
                content = choice['message'].get('content', '')
            elif 'text' in choice:
                content = choice.get('text', '')
        
        if content:
            logger.info(f"Finished Generating Recommendations with vLLM")
            logger.info(f"Response length: {len(content)}")
            return content
        else:
            logger.warning("vLLM returned empty response")
            return "Error: Empty response from vLLM"
            
    except requests.exceptions.Timeout:
        logger.error(f"Error: Request to vLLM timed out after {vllm_timeout} seconds")
        return "Error: Request timed out"
    except Exception as e:
        logger.error(f"Error generating recommendations with vLLM: {e}")
        logger.error(f"Full error details: {str(e)}")
        import traceback
        traceback.print_exc()
        return "Error generating recommendations"


def get_priority_recommendations_vllm(summary: str, bearer_token: Optional[str] = None) -> Dict:
    """
    Generate high-priority recommendations using vLLM.
    Also includes classification using the same labels as zero-shot for comparison.
    
    Args:
        summary (str): The meeting summary text
        bearer_token (str, optional): Token Bearer para autenticación OAuth2
        
    Returns:
        dict: Dictionary with 'priority_items' and 'ollama_classification' keys
    """
    logger.info(f"Generating Priority Recommendations and Classification using vLLM")
    logger.info(f"Summary length: {len(summary)}")
    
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
    
    # Obtener configuración de vLLM
    vllm_url = os.getenv('VLLM_API_URL', None)
    if not vllm_url:
        try:
            vllm_url = getattr(config, 'vllm_url', None)
        except:
            pass
    
    if not vllm_url:
        vllm_url = os.getenv('VLLM_API_URL', 'http://localhost:8000/v1/chat/completions')
    
    vllm_model = os.getenv('VLLM_MODEL', getattr(config, 'vllm_model', 'Llama-3.3-70B-Instruct-FP8') if hasattr(config, 'vllm_model') else 'Llama-3.3-70B-Instruct-FP8')
    vllm_timeout = int(os.getenv('VLLM_TIMEOUT', getattr(config, 'vllm_timeout', 300) if hasattr(config, 'vllm_timeout') else 300))
    
    # Asegurar que la URL tenga el endpoint correcto
    if '/v1/chat/completions' not in vllm_url:
        vllm_url = vllm_url.rstrip('/') + '/v1/chat/completions'
    
    data = {
        "model": vllm_model,
        "messages": [
            {"role": "user", "content": prompt.format(summary=summary, labels_text=labels_text)}
        ],
        "max_tokens": 1500,  # Más tokens para priority + classification
        "temperature": 0.2,
        "stream": False
    }
    
    headers = {'Content-Type': 'application/json'}
    if bearer_token and ('/vllm/' in vllm_url or vllm_url.startswith('https://')):
        headers['Authorization'] = f'Bearer {bearer_token}'
    
    verify_ssl = True
    if vllm_url.startswith('https://127.0.0.1') or vllm_url.startswith('https://localhost'):
        verify_ssl = False
    
    logger.info(f"Making request to vLLM at: {vllm_url}")
    logger.info(f"Model: {vllm_model}")
    
    try:
        response = requests.post(vllm_url, json=data, headers=headers, timeout=vllm_timeout, verify=verify_ssl)
        logger.info(f"Response status: {response.status_code}")
        response.raise_for_status()
        result = response.json()
        
        content = None
        if 'choices' in result and len(result['choices']) > 0:
            choice = result['choices'][0]
            if 'message' in choice:
                content = choice['message'].get('content', '')
            elif 'text' in choice:
                content = choice.get('text', '')
        
        if not content:
            logger.warning("vLLM returned empty response")
            return {
                'priority_items': "Error: Empty response from vLLM",
                'ollama_classification': None
            }
        
        logger.info(f"Finished Generating Priority Recommendations and Classification with vLLM")
        logger.info(f"Response length: {len(content)}")
        
        # Parsear la respuesta (mismo código que recommendations.py)
        priority_items_text = content
        ollama_classification = None
        
        # Intentar extraer la clasificación de la respuesta
        # (Usar el mismo código de parsing que recommendations.py)
        classification_match = re.search(
            r'\*\*Classification:\*\*\s*([^\n*]+)',
            content,
            re.IGNORECASE
        )
        
        if not classification_match:
            classification_match = re.search(
                r'Classification:\s*([^\n]+)',
                content,
                re.IGNORECASE
            )
        
        confidence_match = re.search(
            r'\*\*Confidence:\*\*\s*([^\n*]+)',
            content,
            re.IGNORECASE
        )
        if not confidence_match:
            confidence_match = re.search(
                r'Confidence:\s*([^\n]+)',
                content,
                re.IGNORECASE
            )
        
        reasoning_match = re.search(
            r'\*\*Reasoning:\*\*\s*([^\n]+(?:\n(?!\*\*)[^\n]+)*)',
            content,
            re.IGNORECASE | re.MULTILINE
        )
        if not reasoning_match:
            reasoning_match = re.search(
                r'Reasoning:\s*([^\n]+(?:\n(?!\*\*)[^\n]+)*)',
                content,
                re.IGNORECASE | re.MULTILINE
            )
        
        if classification_match:
            classification_label = classification_match.group(1).strip()
            classification_label = re.sub(r'[*\[\]"\']', '', classification_label).strip()
            
            logger.info(f"Extracted label: '{classification_label}'")
            
            # Verificar que la etiqueta esté en la lista de etiquetas válidas
            classification_label_lower = classification_label.lower()
            matched_label = None
            
            def normalize_label(label):
                return re.sub(r'[-\s]+', ' ', label.lower().strip())
            
            normalized_extracted = normalize_label(classification_label)
            
            for label in classification_labels:
                label_lower = label.lower()
                normalized_label = normalize_label(label)
                
                if normalized_label == normalized_extracted or label_lower == classification_label_lower:
                    matched_label = label
                    logger.info(f"Match found: {label}")
                    break
                
                if classification_label_lower in label_lower or label_lower in classification_label_lower:
                    matched_label = label
                    break
            
            if matched_label:
                ollama_classification = {
                    'label': matched_label,
                    'original_label': classification_label,
                    'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                    'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                    'model_type': 'vllm_llm'
                }
                logger.info(f"SUCCESS: Classified as: {matched_label}")
            else:
                logger.warning(f"Classification label '{classification_label}' not found in valid labels")
                ollama_classification = {
                    'label': classification_label,
                    'original_label': classification_label,
                    'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                    'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                    'model_type': 'vllm_llm',
                    'warning': 'Label not in standard classification list'
                }
        
        return {
            'priority_items': priority_items_text,
            'ollama_classification': ollama_classification
        }
        
    except requests.exceptions.Timeout:
        logger.error(f"Error: Request to vLLM timed out after {vllm_timeout} seconds")
        return {
            'priority_items': "Error: Request timed out",
            'ollama_classification': None
        }
    except Exception as e:
        logger.error(f"Error generating priority recommendations with vLLM: {e}")
        logger.error(f"Full error details: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'priority_items': "Error generating priority recommendations",
            'ollama_classification': None
        }

