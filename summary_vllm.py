import os
import requests
import json
import logging
from typing import Optional
from config import get_config

logger = logging.getLogger(__name__)

def get_minutes_of_meeting_vllm(conversation: str, speaker_note: str = "", bearer_token: Optional[str] = None) -> str:
    """
    Generate meeting summary using vLLM with OpenAI-compatible API
    
    Args:
        conversation (str): Texto de la conversación a resumir
        speaker_note (str, optional): Nota sobre los hablantes (de diarización)
        bearer_token (str, optional): Token Bearer para autenticación OAuth2
    """
    config = get_config()
    
    logger.info(f"Generating Summary using vLLM")
    logger.info(f"Conversation length: {len(conversation)}")
    if speaker_note:
        logger.info(f"Speaker information available: {speaker_note[:100]}...")
    
    prompt = """<|user|>The conversation is given below:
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
    
    # Obtener configuración de vLLM
    vllm_url = os.getenv('VLLM_API_URL', None)
    if not vllm_url:
        # Intentar desde config.json si existe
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
    
    # Formato para vLLM (OpenAI-compatible)
    data = {
        "model": vllm_model,
        "messages": [
            {"role": "user", "content": prompt.format(conversation=conversation, speaker_note=speaker_note)}
        ],
        "max_tokens": 2000,
        "temperature": 0.2,
        "stream": False
    }
    
    # Preparar headers
    headers = {'Content-Type': 'application/json'}
    if bearer_token and ('/vllm/' in vllm_url or vllm_url.startswith('https://')):
        headers['Authorization'] = f'Bearer {bearer_token}'
    
    # Deshabilitar verificación SSL si es conexión local HTTPS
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
        
        # Extraer contenido de la respuesta
        content = None
        if 'choices' in result and len(result['choices']) > 0:
            choice = result['choices'][0]
            if 'message' in choice:
                content = choice['message'].get('content', '')
            elif 'text' in choice:
                content = choice.get('text', '')
        
        if content:
            logger.info(f"Finished Generating MoM with vLLM")
            logger.info(f"Response length: {len(content)}")
            return content
        else:
            logger.warning("vLLM returned empty response")
            return "Error: Empty response from vLLM"
            
    except requests.exceptions.Timeout:
        logger.error(f"Error: Request to vLLM timed out after {vllm_timeout} seconds")
        return "Error: Request timed out"
    except Exception as e:
        logger.error(f"Error generating summary with vLLM: {e}")
        logger.error(f"Full error details: {str(e)}")
        import traceback
        traceback.print_exc()
        return "Error generating summary"

