import requests

# URL de tu API Ollama local
OLLAMA_API_URL = "http://localhost:11434/v1/chat/completions"

# Tu mensaje SWIFT MT566
swift_message = """
{1:F01BANKBEBBAXXX0000000000}{2:I566BANKUS33XXXXN}{4:
:20:REFERENCE123
:23G:NEWM
:22F:CAWU
:98A::STAT//20251125
:35B:ISIN US1234567890
:36:100,50
-}
"""

# Prompt para que Llama3 interprete y genere Markdown
prompt = f"""
Interpreta este mensaje SWIFT MT566 y devuélvelo en una estructura legible en Markdown, con títulos y campos claros:

{swift_message}
"""

# Configuración del request
data = {
    "model": "llama3.3",
    "messages": [
        {"role": "user", "content": prompt}
    ],
    "max_tokens": 500  # ajusta según necesidad
}

# Enviar request a Ollama API
response = requests.post(OLLAMA_API_URL, json=data)

# Extraer la respuesta
if response.status_code == 200:
    result = response.json()
    print(result['choices'][0]['message']['content'])
else:
    print("Error:", response.status_code, response.text)
