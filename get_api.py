import re

with open(r'C:\Users\ADMIN\.gemini\antigravity-ide\brain\88b149a4-b6dd-476a-8483-80377403b903\.system_generated\steps\24\content.md', 'r', encoding='utf-8') as f:
    html = f.read()

text = re.sub(r'<[^>]+>', '\n', html)
text = re.sub(r'\n+', '\n', text)

with open('api_docs.txt', 'w', encoding='utf-8') as f:
    f.write(text)
