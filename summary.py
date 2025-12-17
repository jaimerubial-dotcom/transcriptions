import os
import requests
import json
from config import get_config

def get_minutes_of_meeting(conversation, speaker_note=""):
    """
    Generate meeting summary using Ollama with centralized configuration
    
    Args:
        conversation (str): Texto de la conversación a resumir
        speaker_note (str, optional): Nota sobre los hablantes (de diarización)
    """
    config = get_config()
    
    print(f"Generating Summary using Ollama")
    print(f"Conversation length: {len(conversation)}")
    if speaker_note:
        print(f"Speaker information available: {speaker_note[:100]}...")
    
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
    
    # Obtener configuración de Ollama desde config.json
    url = config.ollama_url
    model = config.ollama_model
    timeout = config.ollama_timeout
    # Manejar caso cuando ollama_options puede ser None
    ollama_options = config.ollama_options
    if ollama_options is None:
        options = {'num_predict': 4096, 'stop': ['<|end|>']}
    else:
        options = ollama_options.copy() if hasattr(ollama_options, 'copy') else dict(ollama_options)
    
    data = {
        "model": model,
        "prompt": prompt.format(conversation=conversation, speaker_note=speaker_note),
        "stream": False,
        "options": options
    }
    
    print(f"Generating MoM")
    print(f"Making request to Ollama at: {url}")
    print(f"Model: {model}")
    try:
        response = requests.post(url, json=data, timeout=timeout)
        print(f"Response status: {response.status_code}")
        response.raise_for_status()
        result = response.json()
        print(f"Finished Generating MoM")
        print(f"Response length: {len(result.get('response', ''))}")
        return result["response"]
    except requests.exceptions.Timeout:
        print(f"Error: Request to Ollama timed out after {timeout} seconds")
        return "Error: Request timed out"
    except Exception as e:
        print(f"Error generating summary: {e}")
        print(f"Full error details: {str(e)}")
        return "Error generating summary"

