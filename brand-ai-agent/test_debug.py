from agents.requirement_analyzer import analyze_brand
import os
from dotenv import load_dotenv

load_dotenv()

def test_discovery():
    model_id = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    print(f"Testing with model: {model_id}")
    try:
        result = analyze_brand(
            model_id=model_id,
            brand_context="Brand Name: Test Brand\nBusiness Goal: Test Goal\nTarget Users: Test Users\nCompetitors: None",
            reference_material="",
            additional_notes=""
        )
        print("Success!")
        print(result)
    except Exception as e:
        print(f"Failed: {e}")
        # Let's see what the agent actually returned if possible
        # We can't easily see it from analyze_brand because it's local
        pass

if __name__ == "__main__":
    test_discovery()
