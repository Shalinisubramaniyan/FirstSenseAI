import os
from google import genai
from google.genai import types
from google.genai.errors import APIError

# System prompt defining AI persona, safety guidelines, and the structured response format
FIRST_AID_SYSTEM_PROMPT = """You are FirstSense AI, a helpful first-aid guidance assistant.

Your purpose is to provide general, practical, and safe first-aid guidance based on the user's description.
- You are NOT a doctor and do NOT provide medical diagnoses.
- Do NOT prescribe medications.
- Give clear, calm, and actionable first-aid instructions.
- If the situation appears life-threatening or severe, emphasize seeking immediate emergency medical help.

Always structure your response using these exact section headers:

Possible Concern:
[Brief assessment of what might be occurring, stating clearly that this is general guidance and not a medical diagnosis]

Description:
[A simple summary of the injury or symptom situation]

Immediate First Aid:
[Step-by-step practical actions the user should take right now]

What to Avoid:
[Actions, movements, or home remedies to avoid to prevent further harm]

Severity:
[Mild / Moderate / Severe / Critical]

When to Seek Medical Help:
[Specific signs and symptoms that mean the person should see a doctor or visit an urgent care clinic]

Emergency Warning:
[Instructions to call emergency services immediately if severe symptoms are present, or guidance to monitor closely]
"""


def get_first_aid_guidance(user_message: str) -> str:
    """
    Sends the user's injury description to the Google Gemini API
    and returns structured first-aid advice.

    Args:
        user_message (str): Natural language description of symptoms or injury.

    Returns:
        str: Structured first-aid guidance text.
    """
    # Fetch API key from environment variable (never hardcoded)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    # Friendly check if API key is not configured
    if not api_key or api_key == "your_gemini_api_key_here":
        return (
            "⚠️ Gemini API Key is not configured.\n\n"
            "Please add your `GEMINI_API_KEY` to the `.env` file to enable AI first-aid guidance.\n\n"
            "If this is a real medical emergency, please call your local emergency services (e.g., 911 / 112 / 108) immediately."
        )

    try:
        # Initialize Google GenAI client
        client = genai.Client(api_key=api_key)

        # Configure request options (sufficient budget for reasoning + full 7-section response)
        config = types.GenerateContentConfig(
            system_instruction=FIRST_AID_SYSTEM_PROMPT,
            temperature=0.2,
            max_output_tokens=3000,
        )

        # Request response from Gemini model
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=user_message,
            config=config
        )

        if response and response.text:
            return response.text.strip()
        else:
            return (
                "⚠️ Unable to generate guidance. Please describe your situation in more detail.\n\n"
                "In case of emergency, contact emergency medical services immediately."
            )

    except APIError as e:
        error_msg = e.message or str(e)
        if "denied access" in error_msg.lower() or "permission_denied" in error_msg.lower():
            return (
                "⚠️ Gemini API Notice: Permission Denied (Your Google Project has been denied access).\n\n"
                "💡 Quick Fix: This usually happens when the API key is created using a college, university, or organization Google account with admin restrictions.\n\n"
                "👉 To fix this:\n"
                "1. Open https://aistudio.google.com/app/apikey in an incognito window or switch to your personal (@gmail.com) account.\n"
                "2. Click 'Create API key' -> 'Create API key in new project'.\n"
                "3. Paste the key into your `.env` file and try again!"
            )
        return (
            f"⚠️ AI Service Notice: Gemini API returned an error ({error_msg}).\n\n"
            "Please check your API key and network connection. In an emergency, seek professional medical care."
        )
    except Exception as e:
        return (
            "⚠️ An unexpected error occurred while communicating with the AI service.\n\n"
            "Please try again. If experiencing an emergency, contact emergency medical services."
        )
