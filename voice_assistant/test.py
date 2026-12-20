import requests

URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:3b"

messages = [
    {
        "role": "system",
        "content": "You are Ram, a personal AI assistant."
    }
]

print("Ram AI connected. Type exit to quit.")

while True:
    command = input("\nYou: ")

    if command.lower() == "exit":
        break

    messages.append({
        "role": "user",
        "content": command
    })

    try:
        response = requests.post(
            URL,
            json={
                "model": MODEL,
                "messages": messages,
                "stream": False
            },
            timeout=180
        )

        response.raise_for_status()

        answer = response.json()["message"]["content"]

        messages.append({
            "role": "assistant",
            "content": answer
        })

        print("\nRam:", answer)

    except Exception as e:
        print("Error:", e)
        messages.pop()