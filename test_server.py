import httpx
import json

def test_api():
    url = "http://127.0.0.1:8000/solve"
    payload = {
        "image_url": "https://upload.wikimedia.org/wikipedia/commons/f/f9/Captcha_1.png"
    }
    
    print("Sending request to server with image URL...")
    try:
        response = httpx.post(url, json=payload, timeout=30.0)
        print(f"Status Code: {response.status_code}")
        print("Response JSON:")
        print(json.dumps(response.json(), indent=4, ensure_ascii=False))
    except Exception as e:
        print(f"Error connecting to server: {e}")

if __name__ == "__main__":
    test_api()
