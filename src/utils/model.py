import os
import requests
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")
NVIDIA_BASE_URL = os.getenv("NVIDIA_BASE_URL")
NVIDIA_EMBEDDING_MODEL = os.getenv("NVIDIA_EMBEDDING_MODEL", "nvidia/nv-embed-v1")
NVIDIA_GENERATION_MODEL = os.getenv("NVIDIA_GENERATION_MODEL", "qwen/qwen3-next-80b-a3b-instruct")
def get_embedding(text: str) -> list:
    client = OpenAI(
        api_key=NVIDIA_API_KEY,
        base_url=NVIDIA_BASE_URL
    )
    response = client.embeddings.create(
        input=[text],
        model=NVIDIA_EMBEDDING_MODEL,
        encoding_format="float",
        extra_body={"input_type": "query", "truncate": "NONE"}
    )
    return response.data[0].embedding

def generate_text(prompt: str, system_prompt: str = "", chat_history: list = None) -> str:
    invoke_url = f"{NVIDIA_BASE_URL}/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Accept": "application/json"
    }

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
        
    if chat_history:
        messages.extend(chat_history)
        
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": NVIDIA_GENERATION_MODEL,
        "messages": messages,
        "max_tokens": 8192,
        "temperature": 0.5,
        "top_p": 0.6,
        # "extra_body": {"chat_template_kwargs": {"thinking": False}},
        "stream": False
    }

    response = requests.post(invoke_url, headers=headers, json=payload)
    if response.status_code == 200:
        try:
            return response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            return f"Error parsing response: {response.text}"
    else:
        return f"Error: {response.status_code} - {response.text}"

if __name__ == '__main__':
    print(get_embedding("Hello World"))
    print(generate_text("Hello World"))