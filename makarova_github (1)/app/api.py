"""Сервис вопрос-ответ: поиск + генерация ответа локальной LLM."""
import os

import requests
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from search import search

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:1.5b")

PROMPT = """Ты помощник сотрудника компании. Отвечай по-русски и только по фрагментам ниже.
Если ответа во фрагментах нет, напиши: "В документах ответ не найден".
В конце укажи название файла-источника.

Фрагменты:
{context}

Вопрос: {question}
Ответ:"""

PAGE = """<!doctype html><meta charset="utf-8"><title>Поиск по регламентам</title>
<body style="font-family:sans-serif;max-width:760px;margin:40px auto;padding:0 16px">
<h2>Поиск по регламентам (RAG)</h2>
<form id="f"><input id="q" style="width:75%;padding:8px" required
 placeholder="За сколько дней подавать заявление на отпуск?">
<button style="padding:8px">Спросить</button></form>
<pre id="out" style="white-space:pre-wrap"></pre>
<script>
document.getElementById('f').onsubmit = async e => {
  e.preventDefault();
  const out = document.getElementById('out');
  out.textContent = 'Ищу...';
  try {
    const r = await fetch('/ask?q=' + encodeURIComponent(document.getElementById('q').value));
    const d = await r.json();
    out.textContent = d.answer + '\\n\\n--- Найденные фрагменты ---\\n' +
      d.sources.map(s => `\\n[${s.file_name} / ${s.section}]\\n${s.content}`).join('\\n');
  } catch (err) { out.textContent = 'Ошибка: ' + err; }
};
</script>"""

app = FastAPI(title="RAG по регламентам")


def generate(question, found):
    context = "\n\n".join(f"[{f['file_name']} / {f['section']}]\n{f['content']}" for f in found)
    try:
        r = requests.post(f"{OLLAMA_URL}/api/generate", timeout=300, json={
            "model": LLM_MODEL, "stream": False, "options": {"temperature": 0},
            "prompt": PROMPT.format(context=context, question=question)})
        r.raise_for_status()
        return r.json()["response"].strip(), True
    except requests.RequestException:
        return "LLM не запущена или не ответила. Ниже найденные фрагменты документов.", False


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/search")
def search_endpoint(q: str = Query(min_length=2), mode: str = Query("hybrid", pattern="^(vector|text|hybrid)$")):
    return search(q, mode)


@app.get("/ask")
def ask(q: str = Query(min_length=2)):
    found = search(q)
    if not found:
        return {"answer": "В документах ответ не найден", "llm_used": False, "sources": []}
    answer, used = generate(q, found)
    return {"answer": answer, "llm_used": used, "sources": found}
