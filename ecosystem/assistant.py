"""Session-bound conversations carried by the form, never by the URL."""
import json
import os
from http.client import HTTPConnection, HTTPException

from django import forms
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods


class Question(forms.Form):
    body = forms.CharField(label="Întrebarea ta", max_length=2000,
                           widget=forms.Textarea(attrs={"rows": 3, "autocomplete": "off"}))


def ask(model, messages):
    payload = {"model": model, "messages": messages, "stream": False, "options": {"num_predict": 300}}
    conn = HTTPConnection("127.0.0.1", 11434, timeout=20)
    try:
        conn.request("POST", "/api/chat", json.dumps(payload), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError
        result = json.loads(raw)
        message = result.get("message") if isinstance(result, dict) else None
        if not isinstance(message, dict) or message.get("role") != "assistant" or not result.get("done"):
            raise ValueError
        answer = message.get("content")
        if not isinstance(answer, str) or not answer.strip() or len(answer) > 4000 or "\x00" in answer:
            raise ValueError
        answer.encode("utf-8")
        return answer
    finally:
        conn.close()


@login_required
@require_http_methods(["GET", "POST"])
def dialog(request):
    model = os.getenv("KASKADER_OLLAMA_MODEL")
    if not model:
        raise Http404
    form = Question(request.POST if request.method == "POST" else None)
    salt = f"ai-dialog:{request.user.pk}:{request.session.session_key}:{model}"
    history = []
    token = request.POST.get("history", "")
    if token:
        try:
            history = signing.loads(token, salt=salt, max_age=900)
        except signing.BadSignature:
            return HttpResponse("Dialog invalid sau expirat. Începe o conversație nouă.", status=400)
    if form.is_valid():
        if request.POST.get("consent") != "yes":
            form.add_error(None, "Confirmă trimiterea conversației la model.")
        elif len(history) >= 8:
            form.add_error(None, "Începe un dialog nou.")
        else:
            messages = history + [{"role": "user", "content": form.cleaned_data["body"]}]
            try:
                answer = ask(model, messages)
            except (HTTPException, ValueError, OSError, RecursionError):
                form.add_error(None, "Modelul nu a răspuns corect. Poți încerca din nou.")
            else:
                history = messages + [{"role": "assistant", "content": answer}]
                token = signing.dumps(history, salt=salt)
                form = Question()
    return render(request, "dialog.html", {
        "title": "Dialog AI", "model": model, "history": history, "token": token,
        "form": form, "remaining": (8 - len(history)) // 2,
    })
