import re

with open(r'd:\Capcha\main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Chunk 1: Add time and owner_tracker
content = content.replace(
"""import base64
import itertools
import asyncio
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, status
from pydantic import BaseModel, Field
import httpx
from PIL import Image
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)""",
"""import base64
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
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

owner_tracker = {}"""
)

# Chunk 2: Add owner to ImageRequest
content = content.replace(
"""    model: Optional[str] = Field(
        default="gemini-2.5-flash",
        description="The Gemini model to use for recognition"
    )""",
"""    model: Optional[str] = Field(
        default="gemini-2.5-flash",
        description="The Gemini model to use for recognition"
    )
    owner: Optional[str] = Field(
        default=None,
        description="Owner or Profile ID to track retry count"
    )"""
)

# Chunk 3: Update solve_image_get
content = content.replace(
"""@app.get("/solve", status_code=status.HTTP_200_OK)
async def solve_image_get(
    image_url: str,
    prompt: Optional[str] = "Read the code or captcha from this image. Return ONLY the alphanumeric code itself, with NO explanations, NO markdown, NO formatting, and NO spaces. If no code is visible, output nothing.",
    model: Optional[str] = "gemini-2.5-flash",
    authorization: Optional[str] = Header(None)
):
    payload = ImageRequest(image_url=image_url, prompt=prompt, model=model)
    return await solve_image(payload, authorization)""",
"""@app.get("/solve", status_code=status.HTTP_200_OK)
async def solve_image_get(
    image_url: str,
    prompt: Optional[str] = "Read the code or captcha from this image. Return ONLY the alphanumeric code itself, with NO explanations, NO markdown, NO formatting, and NO spaces. If no code is visible, output nothing.",
    model: Optional[str] = "gemini-2.5-flash",
    owner: Optional[str] = None,
    authorization: Optional[str] = Header(None)
):
    payload = ImageRequest(image_url=image_url, prompt=prompt, model=model, owner=owner)
    return await solve_image(payload, authorization)"""
)

# Chunk 4: Update solve_image tracking
content = content.replace(
"""@app.post("/solve", status_code=status.HTTP_200_OK)
async def solve_image(payload: ImageRequest, authorization: Optional[str] = Header(None)):
    # 1. Determine API Key to use
    request_api_key = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        if token:
            request_api_key = token

    # Use provided key or next key from rotation
    api_key_to_use = request_api_key or get_next_api_key()
    
    if not api_key_to_use:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Gemini API Key not found. Please provide it in api_keys.txt, .env file, or as a Bearer Token."
        )

    logger.info(f"Processing image URL: {payload.image_url}")""",
"""@app.post("/solve", status_code=status.HTTP_200_OK)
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
        
        logger.info(f"Owner {payload.owner} retry count: {tracker['count']}")
        if tracker["count"] >= 3:
            logger.info(f"Owner {payload.owner} tried 3 times. Bypassing Gemini.")
            use_capsieure_directly = True
            tracker["count"] = 0

    # 2. Extract Bearer Token
    request_api_key = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        if token:
            request_api_key = token

    logger.info(f"Processing image URL: {payload.image_url}")"""
)

# Chunk 5: Gemini loop replacement
old_gemini_block = """    # 4. Call Gemini REST API directly using httpx
    gemini_url = f"https://generativelanguage.googleapis.com/v1beta/models/{payload.model}:generateContent?key={api_key_to_use}"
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

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            gemini_resp = await client.post(gemini_url, json=gemini_payload)
            
            if gemini_resp.status_code != 200:
                error_detail = gemini_resp.text
                logger.error(f"Gemini API Error: {gemini_resp.status_code} - {error_detail}")
                
                # If rate limited (429), or quota exceeded, surface a clear message
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Gemini API returned error {gemini_resp.status_code}: {error_detail}"
                )
                
            data = gemini_resp.json()
            
            # Parse response
            try:
                result_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            except (KeyError, IndexError):
                result_text = ""
                
            logger.info(f"Gemini output: {result_text}")
            
            if result_text:
                return {
                    "status": "success",
                    "code": result_text
                }
            else:
                logger.warning("Gemini returned empty result.")

    except HTTPException as e:
        logger.warning(f"Gemini HTTP error: {e.detail}")
    except Exception as e:
        logger.error(f"Unexpected error in Gemini: {e}")"""

new_gemini_block = """    # 4. Call Gemini REST API or Bypass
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
        logger.info("Bypassing Gemini due to retry count...")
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
                            
                        logger.info(f"Gemini output: {result_text}")
                        
                        if result_text:
                            return {
                                "status": "success",
                                "code": result_text
                            }
                        else:
                            logger.warning("Gemini returned empty result.")
                            break # Break loop, image is unreadable, fallback to capsieure
                    else:
                        logger.warning(f"Gemini API Error (attempt {attempt+1}/{max_attempts}): {gemini_resp.status_code} - {gemini_resp.text}")
                        continue # Try next key in rotation

            except Exception as e:
                logger.error(f"Unexpected error calling Gemini (attempt {attempt+1}/{max_attempts}): {e}")
                continue # Try next key in rotation"""

content = content.replace(old_gemini_block, new_gemini_block)

with open(r'd:\Capcha\main.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Updated main.py successfully")
