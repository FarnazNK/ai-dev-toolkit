"""How an application (e.g. rag-agent) uses the library.

pip install "promptlib @ git+https://github.com/FarnazNK/ai-dev-toolkit@v1"
"""

from promptlib import load_prompt

# Pin the version in production so a library update never silently changes behaviour.
prompt = load_prompt("rag/answer_with_citations", version="1.1.0")

rendered = prompt.render(
    question="When was Acme founded?",
    documents=[
        {"id": "d1", "text": "Acme Corp was founded in 1998 in Calgary."},
        {"id": "d2", "text": "Acme has 400 employees."},
    ],
)

print(rendered.system)
print("---")
print(rendered.user)
print("---")
print("model hints:", rendered.model_hints)
# Log rendered.id and rendered.version with every LLM call, so each answer can be traced
# to the exact prompt that produced it.
