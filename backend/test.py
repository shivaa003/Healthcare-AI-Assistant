# test_models.py
from google import genai
import os
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# List available models
print("Available models:")
for model in client.models.list():
    print(f"  - {model.name}")
    
# Test embedding with different model names
test_models = [
    "models/text-embedding-004",
    "models/embedding-gecko-001", 
    "models/embedding-001",
    "text-embedding-004",
    "gemini-embedding-001"
]

for model_name in test_models:
    try:
        response = client.models.embed_content(
            model=model_name,
            contents="test"
        )
        print(f"\n✓ Working model: {model_name}")
        print(f"  Embedding dimension: {len(response.embeddings[0].values)}")
        break
    except Exception as e:
        print(f"✗ {model_name}: {str(e)[:50]}")