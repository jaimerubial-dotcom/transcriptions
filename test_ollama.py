import requests
import json

def test_ollama():
    """Test if Ollama is working correctly"""
    print("Testing Ollama connection...")
    
    url = "http://localhost:11434/api/generate"
    
    # Simple test prompt
    data = {
        "model": "llama3.3",
        "prompt": "Hello, how are you?",
        "stream": False,
        "options": {
            "num_predict": 50
        }
    }
    
    try:
        print(f"Making request to: {url}")
        print(f"Model: llama3.3")
        response = requests.post(url, json=data, timeout=30)
        print(f"Response status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"Success! Response: {result.get('response', 'No response')}")
            return True
        else:
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("Error: Could not connect to Ollama. Make sure it's running on localhost:11434")
        return False
    except requests.exceptions.Timeout:
        print("Error: Request timed out. Ollama might be overloaded or not responding")
        return False
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    test_ollama() 