import os
import requests
import json
import logging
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

def get_minutes_of_meeting_vllm(conversation: str, speaker_note: str = "", bearer_token: Optional[str] = None) -> str:
    """
    Generate meeting summary using vLLM with centralized configuration.
    
    Args:
        conversation (str): Texto de la conversación a resumir
        speaker_note (str, optional): Nota sobre los hablantes (de diarización)
        bearer_token: Token Bearer para autenticación OAuth2 (opcional)
    """
    config = get_config()
    
    logger.info("Generating Summary using vLLM")
    logger.info(f"Conversation length: {len(conversation)}")
    if speaker_note:
        logger.info(f"Speaker information available: {speaker_note[:100]}...")
    
    prompt = f"""<|user|>The conversation is given below:
======
{conversation}
======
You are provided with the above conversation. {speaker_note}Develop a comprehensive summary points using the the following Instructions given below.

### Instructions Begin ###
1. You will analyse the part of conversation and provide me comprehensive summary in bullet points.
2. You will stick to the facts of the conversations and ensure all points are clear and thorough.
3. If any part of the conversation is unclear, think step by step based on the context of the conversation, and then try to summarize it.
4. Use proper markdown format with bullet points using "-" for main points and "  -" for sub-points.
5. Structure your response with clear headings using ## for main sections.
6. Use **bold** for emphasis and important terms.
### Instructions End ###

Generate a comprehensive bullet point based summary using the above conversation and Instructions. Format your response in proper markdown.<|end|>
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
        logger.error("VLLM_API_URL no está configurada. No se puede generar resumen con vLLM.")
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
        "max_tokens": 4096,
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
