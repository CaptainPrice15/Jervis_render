import sys
sys.path.append(r'C:\Users\goura\OneDrive\Documents\Python\Jervis')

from jarvis_ai.config import load_settings
from jarvis_ai.assistant import JarvisAssistant

def test_suggestions():
    settings = load_settings()
    assistant = JarvisAssistant(settings)

    # Simulate a few user interactions
    test_inputs = [
        "Hello Jarvis",
        "I want to learn Python programming",
        "Write a function to calculate fibonacci numbers",
        "What is the weather today?",
        "exit"
    ]

    for user_text in test_inputs:
        if user_text.lower() == "exit":
            break
        print(f"You: {user_text}")
        response = assistant.reply(user_text)
        print(f"Jarvis: {response}\n")

if __name__ == "__main__":
    test_suggestions()