import requests
import os

from dotenv import load_dotenv

load_dotenv()

token = "EAAeYI98ITsIBRroPPzOQC3EYNCTVPqEYm5uJnYtZBjZBdkSYg6eTZC4OlJRvUZCinixv8qpM5jgAwu8lhFnezYjgcDx2zbxERNFjHMsZCJhQCloGreCjZCbLtX7le74sZAT4RZAaLwG6OSqxjoD8W2YRbrj4qmkolvs2oLSZBymuU6N2wWcgGqLYZBjzimLWDG1rl5F6SEICtMYqhnodlYOjvwdwwyZAL7iJadKjWwoyVAeFOloLnhXyS4RA9qZBpIMipMjRakClLZBZCAXeKSUUwCZCWZAi"
phone_number_id = "1045905425282398"

url = f"https://graph.facebook.com/v25.0/{phone_number_id}/messages"

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}

payload = {
    "messaging_product": "whatsapp",
    "to": "918529778006",
    "type": "text",
    "text": {
        "body": "Hello from API"
    }
}

r = requests.post(url, headers=headers, json=payload)

print(r.status_code)
print(r.text)
