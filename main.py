import io
import os
import logging
import base64
import itertools
import asyncio
import time
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, status
from pydantic import BaseModel, Field
import httpx
from PIL import Image
from dotenv import load_dotenv

# Setup logging
# Tắt bớt log rác của thư viện HTTPX
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

owner_tracker = {}

# Load environment variables
load_dotenv()

# Load API Keys
API_KEYS = []
if os.path.exists("api_keys.txt"):
    with open("api_keys.txt", "r", encoding="utf-8") as f:
        API_KEYS = [line.strip() for line in f if line.strip()]

# Fallback to .env if api_keys.txt is empty or missing
if not API_KEYS:
    env_key = os.getenv("GEMINI_API_KEY")
    if env_key:
        API_KEYS.append(env_key)

if not API_KEYS:
    logger.warning("No Gemini API keys found! Please add keys to api_keys.txt or set GEMINI_API_KEY in .env")
else:
    logger.info(f"Loaded {len(API_KEYS)} API key(s) for rotation.")

# Iterator for round-robin rotation
api_key_cycle = itertools.cycle(API_KEYS) if API_KEYS else None

def get_next_api_key():
    if not api_key_cycle:
        return None
    return next(api_key_cycle)

app = FastAPI(
    title="Gemini Image Recognition Server",
    description="A server to extract codes/captchas from image URLs using Gemini REST API with key rotation",
    version="1.1.0"
)

class ImageRequest(BaseModel):
    image_url: str = Field(..., description="The direct URL of the image to process", example="https://example.com/captcha.png")
    prompt: Optional[str] = Field(
        default="Read the code or captcha from this image. It is EXACTLY 5 alphanumeric characters long. Return ONLY the 5-character code itself, with NO explanations, NO markdown, NO formatting, and NO spaces. If no code is visible, output nothing.",
        description="Custom prompt to send to Gemini alongside the image"
    )
    model: Optional[str] = Field(
        default="gemini-2.5-flash",
        description="The Gemini model to use for recognition"
    )
    owner: Optional[str] = Field(
        default=None,
        description="Owner or Profile ID to track retry count"
    )

async def solve_with_capsieure(b64_data: str, owner: str = "Unknown") -> Optional[str]:
    api_key = os.getenv("CAPSIEURE_API_KEY")
    if not api_key:
        logger.error("CAPSIEURE_API_KEY not found in environment.")
        return None
        
    create_url = "https://api.capsieure.com/createTask"
    get_result_url = "https://api.capsieure.com/getTaskResult"
    
    payload_create = {
        "clientKey": api_key,
        "task": {
            "type": "ImageToTextTask",
            "body": b64_data,
            "minLength": 5,
            "maxLength": 5
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp_create = await client.post(create_url, json=payload_create)
            if resp_create.status_code != 200:
                logger.error(f"[{owner}] [CAPSIEURE] FAIL: HTTP {resp_create.status_code}")
                return None
            
            data_create = resp_create.json()
            if data_create.get("errorId") != 0:
                logger.error(f"[{owner}] [CAPSIEURE] ERROR: {data_create.get('errorDescription', data_create)}")
                return None
                
            task_id = data_create.get("taskId")
            if not task_id:
                return None
                
            logger.info(f"[{owner}] [CAPSIEURE] Task {task_id} created. Polling...")
            
            payload_get = {
                "clientKey": api_key,
                "taskId": task_id
            }
            
            for _ in range(15):  # Max 30 seconds
                await asyncio.sleep(2)
                resp_get = await client.post(get_result_url, json=payload_get)
                if resp_get.status_code != 200:
                    continue
                
                data_get = resp_get.json()
                if data_get.get("errorId") != 0:
                    logger.error(f"[{owner}] [CAPSIEURE] ERROR: {data_get.get('errorDescription', data_get)}")
                    return None
                    
                status = data_get.get("status")
                if status == "ready":
                    solution = data_get.get("solution", {})
                    result = solution.get("text") or solution.get("gRecaptchaResponse") or str(solution)
                    logger.info(f"[{owner}] [CAPSIEURE] SOLVED: {result}")
                    return result
                    
            logger.warning(f"[{owner}] [CAPSIEURE] TIMEOUT")
            return None
            
    except Exception as e:
        logger.error(f"[{owner}] [CAPSIEURE] CRITICAL ERROR: {e}")
        return None

@app.get("/")
def read_root():
    return {
        "status": "online",
        "message": "Gemini Image Recognition Server is running.",
        "loaded_keys": len(API_KEYS),
        "docs_url": "/docs"
    }

@app.get("/solve", status_code=status.HTTP_200_OK)
async def solve_image_get(
    image_url: str,
    prompt: Optional[str] = "Read the code or captcha from this image. It is EXACTLY 5 alphanumeric characters long. Return ONLY the 5-character code itself, with NO explanations, NO markdown, NO formatting, and NO spaces. If no code is visible, output nothing.",
    model: Optional[str] = "gemini-2.5-flash",
    owner: Optional[str] = None,
    authorization: Optional[str] = Header(None)
):
    payload = ImageRequest(image_url=image_url, prompt=prompt, model=model, owner=owner)
    return await solve_image(payload, authorization)

@app.post("/solve", status_code=status.HTTP_200_OK)
async def solve_image(payload: ImageRequest, authorization: Optional[str] = Header(None)):
    # 1. Determine User Retry Tracker
    use_capsieure_directly = False
    if payload.owner:
        now = time.time()
        tracker = owner_tracker.get(payload.owner, {"count": 0, "last_time": 0})
        
        if now - tracker["last_time"] < 60:
            tracker["count"] += 1
        else:
            tracker["count"] = 1
            
        tracker["last_time"] = now
        owner_tracker[payload.owner] = tracker
        
        
        if tracker["count"] >= 3:
            logger.warning(f"[{payload.owner}] [SYSTEM] 3 retries detected. Bypassing Gemini.")
            use_capsieure_directly = True
            tracker["count"] = 0

    # 2. Extract Bearer Token
    request_api_key = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        if token:
            request_api_key = token

    owner_str = payload.owner or "Unknown"
    logger.info(f"[{owner_str}] --- NEW REQUEST ---")

    # 2. Extract from data URI, base64, or Download the image
    if payload.image_url.startswith("http://") or payload.image_url.startswith("https://"):
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
            }
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers=headers) as client:
                response = await client.get(payload.image_url)
                if response.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Failed to download image. HTTP Status: {response.status_code}"
                    )
                image_bytes = response.content
        except Exception as e:
            logger.error(f"Error downloading image: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Error downloading image: {str(e)}"
            )
    else:
        # Treat as base64 data
        try:
            encoded = payload.image_url
            if encoded.startswith("data:"):
                _, encoded = encoded.split(",", 1)
            # Restore '+' if they were URL-decoded as spaces
            encoded = encoded.replace(" ", "+")
            image_bytes = base64.b64decode(encoded)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid base64 or data URI format."
            )

    # 3. Validate and convert image to base64
    try:
        image = Image.open(io.BytesIO(image_bytes))
        # Convert to RGB to ensure JPEG compatibility (removes alpha channel if present)
        if image.mode != "RGB":
            image = image.convert("RGB")
            
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        b64_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
        mime_type = "image/jpeg"
    except Exception as e:
        logger.error(f"Invalid image format: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The downloaded content is not a valid image format."
        )

    # 4. Call Gemini REST API or Bypass
    gemini_payload = {
        "contents": [
            {
                "parts": [
                    {"text": payload.prompt},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": b64_data
                        }
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.1
        }
    }

    if use_capsieure_directly:
        pass
    else:
        max_attempts = len(API_KEYS) if API_KEYS else 1
        if request_api_key:
            max_attempts = 1
            
        for attempt in range(max_attempts):
            current_api_key = request_api_key or get_next_api_key()
            if not current_api_key:
                logger.error("No Gemini API key available.")
                break
                
            gemini_url = f"https://generativelanguage.googleapis.com/v1beta/models/{payload.model}:generateContent?key={current_api_key}"
            
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    gemini_resp = await client.post(gemini_url, json=gemini_payload)
                    
                    if gemini_resp.status_code == 200:
                        data = gemini_resp.json()
                        try:
                            result_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                        except (KeyError, IndexError):
                            result_text = ""
                            
                        
                        
                        if result_text and len(result_text) == 5:
                            logger.info(f"[{owner_str}] [GEMINI] SOLVED: {result_text}")
                            return {
                                "status": "success",
                                "code": result_text,
                                "provider": "gemini"
                            }
                        else:
                            logger.warning(f"[{owner_str}] [GEMINI] FAIL: Invalid length '{result_text}'")
                            break # Break loop, image is unreadable, fallback to capsieure
                    else:
                        logger.warning(f"[{owner_str}] [GEMINI] API ERROR (Try {attempt+1}): HTTP {gemini_resp.status_code}")
                        continue # Try next key in rotation

            except Exception as e:
                logger.error(f"[{owner_str}] [GEMINI] CRITICAL ERROR: {e}")
                continue # Try next key in rotation
        
    # --- FALLBACK TO CAPSIEURE ---
    
    capsieure_result = await solve_with_capsieure(b64_data, owner_str)
    
    if capsieure_result:
        return {
            "status": "success",
            "code": capsieure_result,
            "provider": "capsieure"
        }
        
    logger.error(f"[{owner_str}] [SYSTEM] ALL PROVIDERS FAILED")
    return {
        "status": "error",
        "code": ""
    }

if __name__ == "__main__":
    import uvicorn
    import sys
    import asyncio
    
    # Sửa lỗi rớt connection/event loop trên Windows khi chạy đa luồng
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "0.0.0.0")
    # Tắt reload và tăng số worker để xử lý song song tốt hơn
    uvicorn.run("main:app", host=host, port=port, workers=4)

