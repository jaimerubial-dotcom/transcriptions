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
    
    Args:
        summary (str): The meeting summary text
        
    Returns:
        str: High-priority recommendations
    """
    print(f"Generating Priority Recommendations using Ollama")
    print(f"Summary length: {len(summary)}")
    
    prompt = """<|user|>Based on the following meeting summary, identify the top 3-5 high-priority items that need immediate attention:

======
{summary}
======

You are a project manager. From the meeting summary above, identify:

### Instructions Begin ###
1. **Urgent Actions**: Tasks that must be completed within 1-3 days
2. **Critical Decisions**: Important decisions that need to be made quickly
3. **Blockers**: Issues that could prevent progress if not addressed
4. **Dependencies**: Items that other tasks depend on

Focus only on the most critical items that require immediate attention.

Please structure your response with proper markdown formatting:
- Use ## for main section headings
- Use "-" for bullet points
- Use "  -" for sub-bullet points
- Use **bold** for emphasis
- Use proper markdown lists and formatting
### Instructions End ###

List the top 3-5 high-priority items with brief explanations of why they're urgent. Format your response in proper markdown.<|end|>
<|assistant|>"""
    
    # Obtener configuración de Ollama desde config.json
    config = get_config()
    url = config.ollama_url
    model = config.ollama_model
    timeout = config.ollama_timeout
    options = config.ollama_options.copy()  # Copiar para no modificar el original
    # Para priority recommendations, usar num_predict más pequeño
    options['num_predict'] = 150
    
    data = {
        "model": model,
        "prompt": prompt.format(summary=summary),
        "stream": False,
        "options": options
    }
    
    print(f"Generating Priority Recommendations")
    print(f"Making request to Ollama at: {url}")
    print(f"Model: {model}")
    try:
        response = requests.post(url, json=data, timeout=timeout)
        print(f"Response status: {response.status_code}")
        response.raise_for_status()
        result = response.json()
        print(f"Finished Generating Priority Recommendations")
        print(f"Response length: {len(result.get('response', ''))}")
        return result["response"]
    except requests.exceptions.Timeout:
        print(f"Error: Request to Ollama timed out after {timeout} seconds")
        return "Error: Request timed out"
    except Exception as e:
        print(f"Error generating priority recommendations: {e}")
        print(f"Full error details: {str(e)}")
        return "Error generating priority recommendations" 
