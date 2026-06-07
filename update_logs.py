import re

with open(r'd:\Capcha\main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update solve_with_capsieure signature and logs
content = content.replace(
    'async def solve_with_capsieure(b64_data: str) -> Optional[str]:',
    'async def solve_with_capsieure(b64_data: str, owner: str = "Unknown") -> Optional[str]:'
)

# Capsieure createTask error
content = content.replace(
    'logger.error(f"Capsieure createTask failed: {resp_create.text}")',
    'logger.error(f"[{owner}] [CAPSIEURE] FAIL: HTTP {resp_create.status_code}")'
)

# Capsieure task creation error (like out of balance)
content = content.replace(
    'logger.error(f"Capsieure createTask returned error: {data_create}")',
    'logger.error(f"[{owner}] [CAPSIEURE] ERROR: {data_create.get(\'errorDescription\', data_create)}")'
)

content = content.replace(
    'logger.info(f"Capsieure task created: {task_id}. Polling for result...")',
    'logger.info(f"[{owner}] [CAPSIEURE] Task {task_id} created. Polling...")'
)

content = content.replace(
    'logger.error(f"Capsieure getTaskResult error: {data_get}")',
    'logger.error(f"[{owner}] [CAPSIEURE] ERROR: {data_get.get(\'errorDescription\', data_get)}")'
)

content = content.replace(
    'logger.info(f"Capsieure solved successfully: {result}")',
    'logger.info(f"[{owner}] [CAPSIEURE] SOLVED: {result}")'
)

content = content.replace(
    'logger.warning("Capsieure polling timed out.")',
    'logger.warning(f"[{owner}] [CAPSIEURE] TIMEOUT")'
)

content = content.replace(
    'logger.error(f"Error calling Capsieure API: {e}")',
    'logger.error(f"[{owner}] [CAPSIEURE] CRITICAL ERROR: {e}")'
)

# 2. Update solve_image logs
content = content.replace(
    'logger.info(f"Processing image URL: {payload.image_url}")',
    'owner_str = payload.owner or "Unknown"\n    logger.info(f"[{owner_str}] --- NEW REQUEST ---")'
)

content = content.replace(
    'logger.info(f"Owner {payload.owner} retry count: {tracker[\'count\']}")',
    ''
)

content = content.replace(
    'logger.info(f"Owner {payload.owner} tried 3 times. Bypassing Gemini.")',
    'logger.warning(f"[{payload.owner}] [SYSTEM] 3 retries detected. Bypassing Gemini.")'
)

content = content.replace(
    'logger.info("Bypassing Gemini due to retry count...")',
    ''
)

content = content.replace(
    'logger.info(f"Gemini output: {result_text}")',
    ''
)

content = content.replace(
    'logger.warning(f"Gemini returned invalid result \'{result_text}\' (not 5 chars). Fallback to Capsieure.")',
    'logger.warning(f"[{owner_str}] [GEMINI] FAIL: Invalid length \'{result_text}\'")'
)

content = content.replace(
    'return {\n                                "status": "success",\n                                "code": result_text,\n                                "provider": "gemini"\n                            }',
    'logger.info(f"[{owner_str}] [GEMINI] SOLVED: {result_text}")\n                            return {\n                                "status": "success",\n                                "code": result_text,\n                                "provider": "gemini"\n                            }'
)

content = content.replace(
    'logger.warning(f"Gemini API Error (attempt {attempt+1}/{max_attempts}): {gemini_resp.status_code} - {gemini_resp.text}")',
    'logger.warning(f"[{owner_str}] [GEMINI] API ERROR (Try {attempt+1}): HTTP {gemini_resp.status_code}")'
)

content = content.replace(
    'logger.error(f"Unexpected error calling Gemini (attempt {attempt+1}/{max_attempts}): {e}")',
    'logger.error(f"[{owner_str}] [GEMINI] CRITICAL ERROR: {e}")'
)

content = content.replace(
    'logger.info("Falling back to Capsieure...")',
    ''
)

content = content.replace(
    'capsieure_result = await solve_with_capsieure(b64_data)',
    'capsieure_result = await solve_with_capsieure(b64_data, owner_str)'
)

content = content.replace(
    'logger.error("Both Gemini and Capsieure failed.")',
    'logger.error(f"[{owner_str}] [SYSTEM] ALL PROVIDERS FAILED")'
)

# 3. Clean up fastapi console noise
content = content.replace(
    '# Setup logging',
    '# Setup logging\n# Tắt bớt log rác của thư viện HTTPX\nlogging.getLogger("httpx").setLevel(logging.WARNING)'
)

with open(r'd:\Capcha\main.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Updated logs successfully")
