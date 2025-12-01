import requests
import json
import time

def test_summary():
    """Test summary generation"""
    print("=== Testing Summary Generation ===")
    
    url = "http://localhost:11434/api/generate"
    
    # Test conversation
    conversation = "Hello, this is a test conversation. We discussed the project timeline and budget."
    
    prompt = """<|user|>The conversation is given below:
======
{conversation}
======

You are provided with the above conversation without any speaker labels. Develop a comprehensive summary points using the the following Instructions given below.

### Instructions Begin ###
1. You will analyse the part of conversation and provide me comprehensive summary in bullet points.
2. You will stict to the facts of the conversations and ensure all points are clear and thorough.
3. If any part of the conversation is unclear, think step by step based on the context of the conversation, and then try to summarize it.
4. Use markdown format to present the summary.
### Instructions End ###

Generate a comprehensive bullet point based summary using the above conversation and Instructions.<|end|>
<|assistant|>"""
    
    data = {
        "model": "llama3.3",
        "prompt": prompt.format(conversation=conversation),
        "stream": False,
        "options": {
            "stop": ["<|end|>"],
            "num_predict": 4096
        }
    }
    
    try:
        print("Making summary request...")
        response = requests.post(url, json=data, timeout=120)
        print(f"Summary response status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            summary = result["response"]
            print(f"Summary generated successfully. Length: {len(summary)}")
            print(f"Summary: {summary[:200]}...")
            return summary
        else:
            print(f"Summary error: {response.text}")
            return None
            
    except Exception as e:
        print(f"Summary error: {e}")
        return None

def test_recommendations(summary):
    """Test recommendations generation"""
    print("\n=== Testing Recommendations Generation ===")
    
    url = "http://localhost:11434/api/generate"
    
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

Please structure your response in clear sections with bullet points for easy reading.
### Instructions End ###

Generate comprehensive recommendations and next steps based on the meeting summary above.<|end|>
<|assistant|>"""
    
    data = {
        "model": "llama3.3",
        "prompt": prompt.format(summary=summary),
        "stream": False,
        "options": {
            "stop": ["<|end|>"],
            "num_predict": 200
        }
    }
    
    try:
        print("Making recommendations request...")
        response = requests.post(url, json=data, timeout=120)
        print(f"Recommendations response status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            recommendations = result["response"]
            print(f"Recommendations generated successfully. Length: {len(recommendations)}")
            print(f"Recommendations: {recommendations[:200]}...")
            return recommendations
        else:
            print(f"Recommendations error: {response.text}")
            return None
            
    except Exception as e:
        print(f"Recommendations error: {e}")
        return None

def test_priority_recommendations(summary):
    """Test priority recommendations generation"""
    print("\n=== Testing Priority Recommendations Generation ===")
    
    url = "http://localhost:11434/api/generate"
    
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
### Instructions End ###

List the top 3-5 high-priority items with brief explanations of why they're urgent.<|end|>
<|assistant|>"""
    
    data = {
        "model": "llama3.3",
        "prompt": prompt.format(summary=summary),
        "stream": False,
        "options": {
            "stop": ["<|end|>"],
            "num_predict": 150
        }
    }
    
    try:
        print("Making priority recommendations request...")
        response = requests.post(url, json=data, timeout=120)
        print(f"Priority recommendations response status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            priority_recommendations = result["response"]
            print(f"Priority recommendations generated successfully. Length: {len(priority_recommendations)}")
            print(f"Priority recommendations: {priority_recommendations[:200]}...")
            return priority_recommendations
        else:
            print(f"Priority recommendations error: {response.text}")
            return None
            
    except Exception as e:
        print(f"Priority recommendations error: {e}")
        return None

def main():
    """Test the full flow"""
    print("Starting full flow test...")
    
    # Test summary
    summary = test_summary()
    if not summary:
        print("Summary generation failed. Stopping test.")
        return
    
    # Test recommendations
    recommendations = test_recommendations(summary)
    if not recommendations:
        print("Recommendations generation failed.")
    
    # Test priority recommendations
    priority_recommendations = test_priority_recommendations(summary)
    if not priority_recommendations:
        print("Priority recommendations generation failed.")
    
    print("\n=== Full Flow Test Complete ===")
    print(f"Summary: {'✓' if summary else '✗'}")
    print(f"Recommendations: {'✓' if recommendations else '✗'}")
    print(f"Priority Recommendations: {'✓' if priority_recommendations else '✗'}")

if __name__ == "__main__":
    main() 