import os
import requests
import json
import logging
import re
from typing import Dict, Any, Optional, List
from config import get_config

logger = logging.getLogger(__name__)

def _normalize_model_name(name: str) -> str:
    """Normaliza el nombre de un modelo para comparación (case-insensitive, sin guiones/espacios extra)."""
    if not name:
        return ""
    return name.strip().lower().replace('_', '-').replace(' ', '-')

def _get_available_vllm_models(vllm_url: str, bearer_token: Optional[str] = None) -> Optional[List[str]]:
    """
    Obtiene la lista de modelos disponibles en vLLM.
    
    Args:
        vllm_url: URL base de vLLM (con /v1/chat/completions)
        bearer_token: Token Bearer para autenticación (opcional)
        
    Returns:
        List[str]: Lista de IDs de modelos disponibles, o None si falla
    """
    try:
        models_url = vllm_url.replace('/v1/chat/completions', '/v1/models')
        if '/v1/completions' in models_url:
            models_url = models_url.replace('/v1/completions', '/v1/models')
        
        headers = {'Content-Type': 'application/json'}
        if bearer_token and ('/vllm/' in vllm_url or vllm_url.startswith('https://')):
            headers['Authorization'] = f'Bearer {bearer_token}'
        
        verify_ssl = True
        if models_url.startswith('https://127.0.0.1') or models_url.startswith('https://localhost'):
            verify_ssl = False
        
        response = requests.get(models_url, headers=headers, timeout=10, verify=verify_ssl)
        
        if response.status_code == 200:
            result = response.json()
            models = result.get('data', [])
            model_ids = [m.get('id') for m in models if m.get('id')]
            logger.info(f"Modelos obtenidos de vLLM: {model_ids}")
            return model_ids
        else:
            logger.warning(f"No se pudieron obtener modelos de vLLM: HTTP {response.status_code}")
            return None
    except Exception as e:
        logger.warning(f"Error obteniendo modelos de vLLM: {e}")
        return None

def get_next_steps_recommendations_vllm(summary: str, bearer_token: Optional[str] = None) -> str:
    """
    Generate actionable recommendations and next steps based on the meeting summary using vLLM.
    
    Args:
        summary (str): The meeting summary text
        bearer_token: Token Bearer para autenticación OAuth2 (opcional)
        
    Returns:
        str: Formatted recommendations and next steps
    """
    logger.info("Generating Recommendations using vLLM")
    logger.info(f"Summary length: {len(summary)}")
    
    config = get_config()
    
    prompt = f"""<|user|>Based on the following meeting summary, provide actionable recommendations and next steps:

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
    
    # Prioridad 1: Variable de entorno VLLM_API_URL
    vllm_url = os.getenv('VLLM_API_URL', None)
    
    # Prioridad 2: Configuración desde config.json
    if not vllm_url:
        try:
            vllm_url = config.vllm_url
            vllm_model = config.vllm_model
            vllm_timeout = config.vllm_timeout
        except:
            vllm_url = 'http://localhost:8000/v1/chat/completions'
            vllm_model = 'Llama-3.3-70B-Instruct-FP8'
            vllm_timeout = 300
    else:
        # Si usamos VLLM_API_URL de entorno, obtener modelo y timeout desde config o env
        vllm_model = os.getenv('VLLM_MODEL', None)
        if not vllm_model:
            try:
                vllm_model = config.vllm_model
            except:
                vllm_model = 'Llama-3.3-70B-Instruct-FP8'
        
        vllm_timeout = int(os.getenv('VLLM_TIMEOUT', '300'))
        try:
            vllm_timeout = config.vllm_timeout
        except:
            pass
    
    if not vllm_url:
        logger.error("VLLM_API_URL no está configurada. No se pueden generar recomendaciones con vLLM.")
        return "Error: VLLM API URL not configured."
    
    # Asegurar que la URL tenga el endpoint correcto
    if '/v1/chat/completions' not in vllm_url and '/v1/completions' not in vllm_url:
        vllm_url = vllm_url.rstrip('/') + '/v1/chat/completions'
    
    # --- Model Availability Check and Selection ---
    # Verificar que el modelo configurado existe antes de usarlo
    logger.info(f"Verificando que el modelo '{vllm_model}' esté disponible...")
    print(f"[vLLM] Verificando disponibilidad del modelo '{vllm_model}'...")
    available_models = _get_available_vllm_models(vllm_url, bearer_token)
    if available_models:
        print(f"[vLLM] Modelos disponibles en vLLM: {available_models}")
        logger.info(f"Modelos disponibles: {available_models}")
        
        # Comparación flexible (case-insensitive, sin espacios extra)
        normalized_requested = _normalize_model_name(vllm_model)
        normalized_available = [_normalize_model_name(m) for m in available_models]
        
        # Buscar coincidencia exacta primero
        if vllm_model in available_models:
            logger.info(f"Modelo '{vllm_model}' encontrado (coincidencia exacta)")
            print(f"[vLLM] ✓ Modelo '{vllm_model}' confirmado como disponible")
        # Buscar coincidencia normalizada
        elif normalized_requested in normalized_available:
            # Encontrar el modelo original que coincide
            matching_model = None
            for orig_model, norm_model in zip(available_models, normalized_available):
                if norm_model == normalized_requested:
                    matching_model = orig_model
                    break
            if matching_model:
                logger.info(f"Modelo '{vllm_model}' coincide con '{matching_model}' (después de normalización)")
                print(f"[vLLM] ✓ Modelo '{vllm_model}' coincide con '{matching_model}' en vLLM")
                vllm_model = matching_model  # Usar el nombre exacto de vLLM
            else:
                logger.warning(f"El modelo '{vllm_model}' no coincide exactamente. Modelos disponibles: {available_models}")
                print(f"[vLLM] WARNING: El modelo '{vllm_model}' no coincide exactamente")
                print(f"[vLLM] Modelos disponibles: {', '.join(available_models)}")
                # Usar el primer modelo disponible
                vllm_model = available_models[0]
                logger.info(f"Usando modelo disponible: {vllm_model}")
                print(f"[vLLM] Usando modelo disponible: {vllm_model}")
        else:
            logger.warning(f"El modelo '{vllm_model}' no está disponible. Modelos disponibles: {available_models}")
            print(f"[vLLM] WARNING: El modelo '{vllm_model}' no está disponible en vLLM")
            print(f"[vLLM] Modelos disponibles en vLLM:")
            for model_id in available_models:
                print(f"  • '{model_id}' (normalizado: '{_normalize_model_name(model_id)}')")
            print(f"[vLLM] Modelo solicitado normalizado: '{normalized_requested}'")
            # Usar el primer modelo disponible
            vllm_model = available_models[0]
            logger.info(f"Usando modelo alternativo disponible: {vllm_model}")
            print(f"[vLLM] Usando modelo alternativo: {vllm_model}")
    else:
        logger.warning("No se pudieron verificar modelos disponibles. Continuando con modelo configurado.")
        print(f"[vLLM] WARNING: No se pudieron obtener modelos disponibles. Usando modelo configurado: '{vllm_model}'")
        print(f"[vLLM] INFO: Esto puede causar un error 404 si el modelo no existe")
    
    # Determine API endpoint and data format
    use_chat_completions = '/v1/chat/completions' in vllm_url
    
    data: Dict[str, Any] = {
        "model": vllm_model,
        "max_tokens": 1000,  # Menor que summary para recommendations
        "temperature": 0.2,
        "stream": False
    }
    
    if use_chat_completions:
        data["messages"] = [{"role": "user", "content": prompt}]
        logger.info(f"Usando endpoint /v1/chat/completions con formato 'messages'.")
    else:
        data["prompt"] = prompt
        logger.info(f"Usando endpoint /v1/completions con formato 'prompt'.")
    
    headers = {'Content-Type': 'application/json'}
    if bearer_token and ('/vllm/' in vllm_url or vllm_url.startswith('https://')):
        headers['Authorization'] = f'Bearer {bearer_token}'
        logger.info(f"Llamando a vLLM a través de Nginx con Bearer Token")
    else:
        logger.info(f"Llamando a vLLM directamente")
    
    verify_ssl = True
    if vllm_url.startswith('https://127.0.0.1') or vllm_url.startswith('https://localhost'):
        verify_ssl = False
        logger.info(f"SSL verification disabled for local HTTPS connection")
    
    # Monitorear estado de GPU antes de hacer la petición (solo informativo)
    # NOTA: vLLM gestiona su propia GPU, este monitoreo es solo para información
    try:
        from vllm_gpu_monitor import log_gpu_status
        logger.info("[vLLM] GPU Status (vLLM manages its own GPU, this is for monitoring only):")
        log_gpu_status(logger)
    except ImportError:
        logger.debug("[vLLM] GPU monitoring module not available (vllm_gpu_monitor.py)")
    except Exception as e:
        logger.debug(f"[vLLM] Could not monitor GPU status: {e}")
    
    try:
        logger.info(f"Realizando petición POST a: {vllm_url}")
        logger.debug(f"Headers: {headers}")
        logger.debug(f"Data keys: {list(data.keys())}")
        logger.debug(f"Model: {vllm_model}")
        logger.debug(f"Prompt length: {len(prompt)} caracteres")
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f"Prompt preview (primeros 500 caracteres): {prompt[:500]}")
        
        response = requests.post(vllm_url, json=data, headers=headers, timeout=vllm_timeout, verify=verify_ssl)
        
        logger.info(f"Response Status: {response.status_code}")
        logger.debug(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            logger.debug(f"Response JSON keys: {list(result.keys())}")
            
            content = None
            if use_chat_completions:
                content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            else: # /v1/completions
                content = result.get('choices', [{}])[0].get('text', '')
            
            if content and content.strip():
                logger.info(f"Análisis recibido exitosamente: {len(content)} caracteres")
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f"Content preview (primeros 200 caracteres): {content[:200]}")
                return content.strip()
            else:
                logger.warning(f"vLLM returned empty response")
                logger.debug(f"Response structure: {json.dumps(result, indent=2)[:500]}")
                return "Error: vLLM returned empty response."
        else:
            logger.error(f"vLLM analysis failed: HTTP {response.status_code}")
            logger.error(f"URL: {vllm_url}")
            logger.error(f"Modelo intentado: {vllm_model}")
            logger.error(f"Response headers: {dict(response.headers)}")
            
            # Intentar parsear respuesta como JSON para obtener detalles del error
            try:
                error_json = response.json()
                error_detail = error_json.get('error', {})
                if isinstance(error_detail, dict):
                    error_msg = error_detail.get('message', 'Unknown error')
                    error_type = error_detail.get('type', 'Unknown type')
                    logger.error(f"Error type: {error_type}, message: {error_msg}")
                else:
                    logger.error(f"Error: {error_detail}")
            except:
                logger.error(f"Response body: {response.text[:500]}")
            
            if response.status_code == 400:
                error_detail = response.text[:500]
                logger.error(f"Error 400 Bad Request: {error_detail}")
                return f"Error 400: Bad Request. Detalles: {error_detail}"
            elif response.status_code == 401:
                logger.error(f"Error 401: Token inválido o expirado. Verifica que el Bearer Token sea válido y no haya expirado.")
                return "Error: Unauthorized - Invalid or expired token."
            elif response.status_code == 404:
                error_info = response.json().get('error', {}) if response.headers.get('content-type', '').startswith('application/json') else {}
                error_message = error_info.get('message', 'Model not found') if isinstance(error_info, dict) else 'Model not found'
                logger.error(f"Error 404: {error_message}")
                return f"Error 404: {error_message}"
            elif response.status_code == 429:
                logger.error(f"Error 429: Too Many Requests. Se ha excedido el límite de peticiones a vLLM.")
                return "Error: Too Many Requests to vLLM."
            elif response.status_code == 502:
                logger.error(f"Error 502: Bad Gateway. Nginx no puede conectar con vLLM.")
                logger.error(f"Verifica que: 1. vLLM esté corriendo en 127.0.0.1:8000. 2. El modelo '{vllm_model}' esté disponible. 3. Nginx esté configurado correctamente para /vllm/.")
                return "Error: Bad Gateway - vLLM or Nginx issue."
            elif response.status_code == 503:
                logger.error(f"Error 503: Service Unavailable. vLLM puede estar sobrecargado o no disponible.")
                return "Error: Service Unavailable - vLLM overloaded or down."
            else:
                logger.error(f"Error inesperado de vLLM: HTTP {response.status_code}. Detalles: {response.text[:200]}")
                return f"Error: Unexpected vLLM error (HTTP {response.status_code})."
    except requests.exceptions.Timeout:
        logger.error(f"vLLM timeout after {vllm_timeout}s. URL intentada: {vllm_url}")
        return "Error: vLLM request timed out."
    except requests.exceptions.ConnectionError as e:
        logger.error(f"Error de conexión con vLLM: {e}. URL intentada: {vllm_url}")
        return f"Error: Connection to vLLM failed: {e}"
    except requests.exceptions.SSLError as e:
        logger.error(f"Error SSL con vLLM: {e}. URL intentada: {vllm_url}")
        return f"Error: SSL connection to vLLM failed: {e}"
    except Exception as e:
        logger.error(f"Error inesperado con vLLM: {e}", exc_info=True)
        return f"Error: Unexpected error during vLLM call: {e}"

def get_priority_recommendations_vllm(summary: str, bearer_token: Optional[str] = None) -> Dict:
    """
    Generate high-priority recommendations and classification using vLLM.
    
    Args:
        summary (str): The meeting summary text
        bearer_token: Token Bearer para autenticación OAuth2 (opcional)
        
    Returns:
        dict: Dictionary with 'priority_items' and 'ollama_classification' keys
        (uses 'ollama_classification' key for compatibility with existing code)
    """
    logger.info("Generating Priority Recommendations and Classification using vLLM")
    logger.info(f"Summary length: {len(summary)}")
    
    config = get_config()
    classification_labels = config.classification_labels
    label_descriptions = config.classification_label_descriptions
    
    # Prioridad 1: Variable de entorno VLLM_API_URL
    vllm_url = os.getenv('VLLM_API_URL', None)
    
    # Prioridad 2: Configuración desde config.json
    if not vllm_url:
        try:
            vllm_url = config.vllm_url
            vllm_model = config.vllm_model
            vllm_timeout = config.vllm_timeout
        except:
            vllm_url = 'http://localhost:8000/v1/chat/completions'
            vllm_model = 'Llama-3.3-70B-Instruct-FP8'
            vllm_timeout = 300
    else:
        # Si usamos VLLM_API_URL de entorno, obtener modelo y timeout desde config o env
        vllm_model = os.getenv('VLLM_MODEL', None)
        if not vllm_model:
            try:
                vllm_model = config.vllm_model
            except:
                vllm_model = 'Llama-3.3-70B-Instruct-FP8'
        
        vllm_timeout = int(os.getenv('VLLM_TIMEOUT', '300'))
        try:
            vllm_timeout = config.vllm_timeout
        except:
            pass
    
    if not vllm_url:
        logger.error("VLLM_API_URL no está configurada. No se pueden generar recomendaciones con vLLM.")
        return {
            'priority_items': "Error: VLLM API URL not configured.",
            'ollama_classification': None
        }
    
    # Asegurar que la URL tenga el endpoint correcto
    if '/v1/chat/completions' not in vllm_url and '/v1/completions' not in vllm_url:
        vllm_url = vllm_url.rstrip('/') + '/v1/chat/completions'
    
    # --- Model Availability Check and Selection ---
    # Verificar que el modelo configurado existe antes de usarlo
    logger.info(f"Verificando que el modelo '{vllm_model}' esté disponible...")
    print(f"[vLLM] Verificando disponibilidad del modelo '{vllm_model}'...")
    available_models = _get_available_vllm_models(vllm_url, bearer_token)
    if available_models:
        print(f"[vLLM] Modelos disponibles en vLLM: {available_models}")
        logger.info(f"Modelos disponibles: {available_models}")
        
        # Comparación flexible (case-insensitive, sin espacios extra)
        normalized_requested = _normalize_model_name(vllm_model)
        normalized_available = [_normalize_model_name(m) for m in available_models]
        
        # Buscar coincidencia exacta primero
        if vllm_model in available_models:
            logger.info(f"Modelo '{vllm_model}' encontrado (coincidencia exacta)")
            print(f"[vLLM] ✓ Modelo '{vllm_model}' confirmado como disponible")
        # Buscar coincidencia normalizada
        elif normalized_requested in normalized_available:
            # Encontrar el modelo original que coincide
            matching_model = None
            for orig_model, norm_model in zip(available_models, normalized_available):
                if norm_model == normalized_requested:
                    matching_model = orig_model
                    break
            if matching_model:
                logger.info(f"Modelo '{vllm_model}' coincide con '{matching_model}' (después de normalización)")
                print(f"[vLLM] ✓ Modelo '{vllm_model}' coincide con '{matching_model}' en vLLM")
                vllm_model = matching_model  # Usar el nombre exacto de vLLM
            else:
                logger.warning(f"El modelo '{vllm_model}' no coincide exactamente. Modelos disponibles: {available_models}")
                print(f"[vLLM] WARNING: El modelo '{vllm_model}' no coincide exactamente")
                print(f"[vLLM] Modelos disponibles: {', '.join(available_models)}")
                # Usar el primer modelo disponible
                vllm_model = available_models[0]
                logger.info(f"Usando modelo disponible: {vllm_model}")
                print(f"[vLLM] Usando modelo disponible: {vllm_model}")
        else:
            logger.warning(f"El modelo '{vllm_model}' no está disponible. Modelos disponibles: {available_models}")
            print(f"[vLLM] WARNING: El modelo '{vllm_model}' no está disponible en vLLM")
            print(f"[vLLM] Modelos disponibles en vLLM:")
            for model_id in available_models:
                print(f"  • '{model_id}' (normalizado: '{_normalize_model_name(model_id)}')")
            print(f"[vLLM] Modelo solicitado normalizado: '{normalized_requested}'")
            # Usar el primer modelo disponible
            vllm_model = available_models[0]
            logger.info(f"Usando modelo alternativo disponible: {vllm_model}")
            print(f"[vLLM] Usando modelo alternativo: {vllm_model}")
    else:
        logger.warning("No se pudieron verificar modelos disponibles. Continuando con modelo configurado.")
        print(f"[vLLM] WARNING: No se pudieron obtener modelos disponibles. Usando modelo configurado: '{vllm_model}'")
        print(f"[vLLM] INFO: Esto puede causar un error 404 si el modelo no existe")
    
    labels_text = "\n".join([
        f"- **{label}**: {label_descriptions.get(label, label)}"
        for label in classification_labels
    ])
    
    prompt = f"""<|user|>Based on the following meeting summary, perform TWO tasks:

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
    
    # Determine API endpoint and data format
    use_chat_completions = '/v1/chat/completions' in vllm_url
    
    data: Dict[str, Any] = {
        "model": vllm_model,
        "max_tokens": 300,  # Para classification + recommendations
        "temperature": 0.2,
        "stream": False
    }
    
    if use_chat_completions:
        data["messages"] = [{"role": "user", "content": prompt}]
        logger.info(f"Usando endpoint /v1/chat/completions con formato 'messages'.")
    else:
        data["prompt"] = prompt
        logger.info(f"Usando endpoint /v1/completions con formato 'prompt'.")
    
    headers = {'Content-Type': 'application/json'}
    if bearer_token and ('/vllm/' in vllm_url or vllm_url.startswith('https://')):
        headers['Authorization'] = f'Bearer {bearer_token}'
        logger.info(f"Llamando a vLLM a través de Nginx con Bearer Token")
    else:
        logger.info(f"Llamando a vLLM directamente")
    
    verify_ssl = True
    if vllm_url.startswith('https://127.0.0.1') or vllm_url.startswith('https://localhost'):
        verify_ssl = False
        logger.info(f"SSL verification disabled for local HTTPS connection")
    
    # Monitorear estado de GPU antes de hacer la petición (solo informativo)
    # NOTA: vLLM gestiona su propia GPU, este monitoreo es solo para información
    try:
        from vllm_gpu_monitor import log_gpu_status
        logger.info("[vLLM] GPU Status (vLLM manages its own GPU, this is for monitoring only):")
        log_gpu_status(logger)
    except ImportError:
        logger.debug("[vLLM] GPU monitoring module not available (vllm_gpu_monitor.py)")
    except Exception as e:
        logger.debug(f"[vLLM] Could not monitor GPU status: {e}")
    
    try:
        logger.info(f"Realizando petición POST a: {vllm_url}")
        logger.debug(f"Headers: {headers}")
        logger.debug(f"Data keys: {list(data.keys())}")
        logger.debug(f"Model: {vllm_model}")
        logger.debug(f"Prompt length: {len(prompt)} caracteres")
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f"Prompt preview (primeros 500 caracteres): {prompt[:500]}")
        
        response = requests.post(vllm_url, json=data, headers=headers, timeout=vllm_timeout, verify=verify_ssl)
        
        logger.info(f"Response Status: {response.status_code}")
        logger.debug(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            logger.debug(f"Response JSON keys: {list(result.keys())}")
            
            full_response = None
            if use_chat_completions:
                full_response = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            else: # /v1/completions
                full_response = result.get('choices', [{}])[0].get('text', '')
            
            if full_response and full_response.strip():
                logger.info(f"Análisis recibido exitosamente: {len(full_response)} caracteres")
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f"Content preview (primeros 200 caracteres): {full_response[:200]}")
                
                # Parsear la respuesta para extraer clasificación y prioridades
                # Usar el mismo formato que Ollama para mantener compatibilidad
                priority_items_text = full_response
                vllm_classification = None
                
                # Importar re para regex
                import re
                
                logger.info(f"[VLLM_CLASSIFICATION] Attempting to extract classification from response (length: {len(full_response)})")
                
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
                    classification_match = re.search(
                        r'(?:##|###)\s*Classification[^\n]*\n[:\-]?\s*([^\n]+)',
                        full_response,
                        re.IGNORECASE | re.MULTILINE
                    )
                
                if classification_match:
                    classification_label = classification_match.group(1).strip()
                    logger.info(f"[VLLM_CLASSIFICATION] Found label: '{classification_label}'")
                    
                    # Buscar Confidence
                    confidence_match = re.search(
                        r'\*\*Confidence:\*\*\s*([^\n]+)',
                        full_response,
                        re.IGNORECASE
                    )
                    if not confidence_match:
                        confidence_match = re.search(
                            r'Confidence:\s*([^\n]+)',
                            full_response,
                            re.IGNORECASE
                        )
                    
                    # Buscar Reasoning
                    reasoning_match = re.search(
                        r'\*\*Reasoning:\*\*\s*([^\n]+(?:\n[^\n]+)*?)(?=\n\n|\n\*\*|$)',
                        full_response,
                        re.IGNORECASE | re.MULTILINE
                    )
                    if not reasoning_match:
                        reasoning_match = re.search(
                            r'Reasoning:\s*([^\n]+(?:\n[^\n]+)*?)(?=\n\n|\n\*\*|$)',
                            full_response,
                            re.IGNORECASE | re.MULTILINE
                        )
                    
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
                    
                    # Buscar coincidencia exacta o fuzzy con las etiquetas válidas
                    matched_label = None
                    classification_label_clean = classification_label.strip('*').strip()
                    
                    # Buscar coincidencia exacta
                    for label in classification_labels:
                        if label == classification_label_clean:
                            matched_label = label
                            break
                    
                    # Si no hay coincidencia exacta, buscar case-insensitive
                    if not matched_label:
                        for label in classification_labels:
                            if label.lower() == classification_label_clean.lower():
                                matched_label = label
                                logger.info(f"[VLLM_CLASSIFICATION] Found label '{label}' in classification context (case-insensitive)")
                                break
                    
                    # Si aún no hay coincidencia, buscar por palabras clave
                    if not matched_label:
                        classification_lower = classification_label_clean.lower()
                        for label in classification_labels:
                            label_lower = label.lower()
                            # Verificar si el label contiene palabras clave del classification_label
                            if any(word in label_lower for word in classification_lower.split() if len(word) > 3):
                                matched_label = label
                                logger.info(f"[VLLM_CLASSIFICATION] Found label '{label}' using keyword matching")
                                break
                    
                    if matched_label:
                        vllm_classification = {
                            'label': matched_label,
                            'original_label': classification_label_clean,
                            'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                            'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                            'model_type': 'vllm_llm'
                        }
                        logger.info(f"[VLLM_CLASSIFICATION] SUCCESS: Classified as: {matched_label}")
                        logger.info(f"[VLLM_CLASSIFICATION] Original label from LLM: {classification_label_clean}")
                        logger.info(f"[VLLM_CLASSIFICATION] Confidence: {vllm_classification['confidence']}")
                    else:
                        logger.warning(f"[VLLM_CLASSIFICATION] WARNING: Classification label '{classification_label_clean}' not found in valid labels")
                        logger.warning(f"[VLLM_CLASSIFICATION] Available labels: {', '.join(classification_labels[:5])}...")
                        # Aún así, guardar la clasificación con advertencia
                        vllm_classification = {
                            'label': classification_label_clean,
                            'original_label': classification_label_clean,
                            'confidence': confidence_match.group(1).strip() if confidence_match else 'Unknown',
                            'reasoning': reasoning_match.group(1).strip() if reasoning_match else 'No reasoning provided',
                            'model_type': 'vllm_llm',
                            'warning': 'Label not in standard classification list'
                        }
                        logger.warning(f"[VLLM_CLASSIFICATION] Saved with warning (label not in standard list)")
                else:
                    logger.warning("[VLLM_CLASSIFICATION] WARNING: Could not extract classification from vLLM response")
                    logger.debug(f"[VLLM_CLASSIFICATION] Response preview (first 800 chars):\n{full_response[:800]}")
                    logger.debug(f"[VLLM_CLASSIFICATION] Response preview (last 500 chars):\n...{full_response[-500:]}")
                    # Intentar buscar cualquier etiqueta válida en toda la respuesta como último recurso
                    response_lower = full_response.lower()
                    for label in classification_labels:
                        if label.lower() in response_lower:
                            logger.info(f"[VLLM_CLASSIFICATION] Found label '{label}' somewhere in response, but not in expected format")
                            # Crear clasificación con la etiqueta encontrada
                            vllm_classification = {
                                'label': label,
                                'original_label': label,
                                'confidence': 'Unknown',
                                'reasoning': 'Label found in response but not in expected format',
                                'model_type': 'vllm_llm',
                                'warning': 'Extracted from response context, not from structured format'
                            }
                            logger.info(f"[VLLM_CLASSIFICATION] Created classification from context: {label}")
                            break
                
                # Retornar con la clave 'ollama_classification' para mantener compatibilidad
                return {
                    'priority_items': priority_items_text,
                    'ollama_classification': vllm_classification
                }
            else:
                logger.warning(f"vLLM returned empty response")
                logger.debug(f"Response structure: {json.dumps(result, indent=2)[:500]}")
                return {
                    'priority_items': "Error: vLLM returned empty response.",
                    'ollama_classification': None
                }
        else:
            logger.error(f"vLLM analysis failed: HTTP {response.status_code}")
            logger.error(f"URL: {vllm_url}")
            logger.error(f"Modelo intentado: {vllm_model}")
            logger.error(f"Response headers: {dict(response.headers)}")
            
            # Intentar parsear respuesta como JSON para obtener detalles del error
            try:
                error_json = response.json()
                error_detail = error_json.get('error', {})
                if isinstance(error_detail, dict):
                    error_msg = error_detail.get('message', 'Unknown error')
                    error_type = error_detail.get('type', 'Unknown type')
                    logger.error(f"Error type: {error_type}, message: {error_msg}")
                else:
                    logger.error(f"Error: {error_detail}")
            except:
                logger.error(f"Response body: {response.text[:500]}")
            
            if response.status_code == 400:
                error_detail = response.text[:500]
                logger.error(f"Error 400 Bad Request: {error_detail}")
                return {
                    'priority_items': f"Error 400: Bad Request. Detalles: {error_detail}",
                    'ollama_classification': None
                }
            elif response.status_code == 401:
                logger.error(f"Error 401: Token inválido o expirado. Verifica que el Bearer Token sea válido y no haya expirado.")
                return {
                    'priority_items': "Error: Unauthorized - Invalid or expired token.",
                    'ollama_classification': None
                }
            elif response.status_code == 404:
                error_info = response.json().get('error', {}) if response.headers.get('content-type', '').startswith('application/json') else {}
                error_message = error_info.get('message', 'Model not found') if isinstance(error_info, dict) else 'Model not found'
                logger.error(f"Error 404: {error_message}")
                return {
                    'priority_items': f"Error 404: {error_message}",
                    'ollama_classification': None
                }
            elif response.status_code == 429:
                logger.error(f"Error 429: Too Many Requests. Se ha excedido el límite de peticiones a vLLM.")
                return {
                    'priority_items': "Error: Too Many Requests to vLLM.",
                    'ollama_classification': None
                }
            elif response.status_code == 502:
                logger.error(f"Error 502: Bad Gateway. Nginx no puede conectar con vLLM.")
                logger.error(f"Verifica que: 1. vLLM esté corriendo en 127.0.0.1:8000. 2. El modelo '{vllm_model}' esté disponible. 3. Nginx esté configurado correctamente para /vllm/.")
                return {
                    'priority_items': "Error: Bad Gateway - vLLM or Nginx issue.",
                    'ollama_classification': None
                }
            elif response.status_code == 503:
                logger.error(f"Error 503: Service Unavailable. vLLM puede estar sobrecargado o no disponible.")
                return {
                    'priority_items': "Error: Service Unavailable - vLLM overloaded or down.",
                    'ollama_classification': None
                }
            else:
                logger.error(f"Error inesperado de vLLM: HTTP {response.status_code}. Detalles: {response.text[:200]}")
                return {
                    'priority_items': f"Error: Unexpected vLLM error (HTTP {response.status_code}).",
                    'ollama_classification': None
                }
    except requests.exceptions.Timeout:
        logger.error(f"vLLM timeout after {vllm_timeout}s. URL intentada: {vllm_url}")
        return {
            'priority_items': "Error: vLLM request timed out.",
            'ollama_classification': None
        }
    except requests.exceptions.ConnectionError as e:
        logger.error(f"Error de conexión con vLLM: {e}. URL intentada: {vllm_url}")
        return {
            'priority_items': f"Error: Connection to vLLM failed: {e}",
            'ollama_classification': None
        }
    except requests.exceptions.SSLError as e:
        logger.error(f"Error SSL con vLLM: {e}. URL intentada: {vllm_url}")
        return {
            'priority_items': f"Error: SSL connection to vLLM failed: {e}",
            'ollama_classification': None
        }
    except Exception as e:
        logger.error(f"Error inesperado con vLLM: {e}", exc_info=True)
        return {
            'priority_items': f"Error: Unexpected error during vLLM call: {e}",
            'ollama_classification': None
        }
