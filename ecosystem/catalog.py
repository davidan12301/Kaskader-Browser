import json
import math
import os
import re
from collections import Counter
from http.client import HTTPConnection, HTTPException

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .communication import MIB
from .community import clips_for, published
from .models import Entry, StoredFile


class Listing(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ["subject", "body", "price"]
        labels = {"subject": "Titlu", "body": "Descriere", "price": "Preț în lei (opțional)"}
        widgets = {"body": forms.Textarea}

    def clean_price(self):
        value = self.cleaned_data["price"]
        if value is not None and value < 0:
            raise forms.ValidationError("Prețul trebuie să fie pozitiv sau zero.")
        return value


class Clip(forms.Form):
    subject = forms.CharField(label="Colecție", required=False, max_length=120)
    body = forms.URLField(label="Link video", assume_scheme="https", required=False, max_length=2000)
    video = forms.FileField(label="Sau un clip WebM de maximum 5 MiB", required=False)

    def clean(self):
        values = super().clean()
        video = values.get("video")
        if bool(video) == bool(values.get("body")):
            raise forms.ValidationError("Alege fie un link, fie un fișier.")
        if video:
            header = video.read(256)
            video.seek(0)
            if (video.size > 5 * MIB or not header.startswith(b"\x1aE\xdf\xa3")
                    or b"\x42\x82\x84webm" not in header):
                raise forms.ValidationError("Este necesar un WebM de cel mult 5 MiB.")
        return values


class Prompt(forms.Form):
    body = forms.CharField(label="Text sau instrucțiune", max_length=4000, widget=forms.Textarea)


def summarize(text):
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    tokens = [set(re.findall(r"\w{4,}", sentence.casefold())) for sentence in sentences]
    counts = Counter(word for words in tokens for word in words)

    def score(index):
        words = tokens[index]
        return sum(counts[word] for word in words) / math.sqrt(max(1, len(words)))

    best = sorted(range(len(sentences)), key=score, reverse=True)[:3]
    return " ".join(sentences[index] for index in sorted(best))


def generate(model, prompt):
    # Fixed loopback destination, without proxies, redirects or credentials.
    connection = HTTPConnection("127.0.0.1", 11434, timeout=30)
    payload = {"model": model, "prompt": prompt, "stream": False, "options": {"num_predict": 300}}
    try:
        connection.request("POST", "/api/generate", json.dumps(payload), {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError
        result = json.loads(response.read(65536))
        if not isinstance(result, dict) or not isinstance(result.get("response"), str):
            raise ValueError
        return result["response"]
    finally:
        connection.close()


@transaction.atomic
def save_clip(form, user):
    video = form.cleaned_data["video"]
    if video:
        used = StoredFile.objects.filter(entry__owner=user, entry__app="shorts").aggregate(n=Sum("size"))
        if (used["n"] or 0) + video.size > 20 * MIB:
            form.add_error("video", "Cota de 20 MiB este depășită.")
            return False
    entry = Entry.objects.create(app="shorts", owner=user, subject=form.cleaned_data["subject"],
                                 body=video.name if video else form.cleaned_data["body"])
    if video:
        StoredFile.objects.create(entry=entry, size=video.size, data=video.read())
    return True


def catalog(request, app, title, entries):
    if app == "shorts" and int(request.META.get("CONTENT_LENGTH") or 0) > 5 * MIB + 65536:
        return HttpResponse("Clip prea mare.", status=413)
    data = request.POST if request.method == "POST" else None
    result = None
    model = os.getenv("KASKADER_OLLAMA_MODEL")
    if app == "market":
        form = Listing(data)
        entries = entries.annotate(flags=Count("reports"))
        if request.GET.get("mine"):
            entries = entries.filter(owner=request.user)
        if request.user.is_staff and request.GET.get("review"):
            entries = Entry.objects.filter(app="market").annotate(flags=Count("reports")).filter(
                Q(flags__gt=0) | Q(hidden=True)
            )
    elif app == "shorts":
        form = Clip(data, request.FILES or None)
        if request.GET.get("community"):
            entries = published().filter(app="shorts")
        elif request.user.is_staff and request.GET.get("review"):
            entries = clips_for(request.user).exclude(publication="private").annotate(
                flags=Count("reports")
            ).filter(Q(publication="pending") | Q(hidden=True) | Q(flags__gt=0))
        entries = entries.select_related("storedfile").defer("storedfile__data")
    else:
        original = entries.filter(pk=int(request.GET["reuse"])).first() if re.fullmatch(r"[0-9]{1,18}", request.GET.get("reuse", "")) else None
        form = Prompt(data, initial={"body": original.body} if original else {})
    if form.is_valid():
        if app == "shorts":
            if save_clip(form, request.user):
                return redirect(request.path)
        elif app == "market":
            listing = form.save(commit=False)
            listing.owner, listing.app = request.user, app
            listing.save()
            return redirect(request.path)
        else:
            body = form.cleaned_data["body"]
            action = data.get("action", "save")
            if action == "summary":
                result = summarize(body)
            elif action == "generate":
                if not model or data.get("consent") != "yes":
                    form.add_error(None, "Selectează explicit trimiterea la modelul configurat.")
                else:
                    try:
                        result = generate(model, body)
                    except (HTTPException, OSError, ValueError):
                        form.add_error(None, "Model indisponibil. Verifică serviciul local.")
            else:
                Entry.objects.create(owner=request.user, app=app, body=body)
                return redirect(request.path)
    query = request.GET.get("q", "").strip()[:120]
    if query:
        entries = entries.filter(Q(subject__icontains=query) | Q(body__icontains=query))
    return render(request, "catalog.html", {
        "filters": request.GET, "app": app, "title": title, "form": form, "query": query, "result": result, "model": model,
        "entries": Paginator(entries.select_related("owner").order_by("-id"), 12).get_page(request.GET.get("page")),
    })


@login_required
@require_POST
def change(request, app, pk):
    if app not in ("market", "shorts", "ai"):
        return HttpResponse(status=404)
    entries = Entry.objects.filter(app=app)
    action = request.POST.get("action")
    if app == "market" and action == "report":
        item = get_object_or_404(entries.exclude(owner=request.user), pk=pk, hidden=False)
        item.reports.add(request.user)
    elif app == "market" and action in ("hide", "restore", "dismiss") and request.user.is_staff:
        item = get_object_or_404(entries, pk=pk)
        if action != "dismiss":
            item.hidden = action == "hide"
            item.save(update_fields=["hidden"])
        if action != "hide":
            item.reports.clear()
    else:
        item = get_object_or_404(entries, pk=pk, owner=request.user)
        if action == "delete":
            item.delete()
        elif app == "market" and action == "edit":
            form = Listing(request.POST, instance=item)
            if not form.is_valid():
                return HttpResponse("Verifică descrierea și prețul.", status=400)
            item.save(update_fields=["subject", "body", "price"])
        else:
            return HttpResponse(status=400)
    return redirect(f"/apps/{app}/")


@login_required
@require_GET
def stream(request, pk):
    clip = get_object_or_404(StoredFile, entry_id=pk, entry__in=clips_for(request.user))
    size = clip.size
    start, end = 0, size - 1
    partial = request.headers.get("Range")
    if partial:
        match = re.fullmatch(r"bytes=([0-9]{0,12})-([0-9]{0,12})", partial)
        if match and not match[1]:
            start = max(0, size - int(match[2] or 0))
        elif match:
            start = int(match[1])
            end = min(end, int(match[2] or end))
        if not match or start > end:
            return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
    response = HttpResponse(clip.data[start:end + 1], content_type="video/webm", status=206 if partial else 200)
    response["Content-Length"] = str(end - start + 1)
    response["Accept-Ranges"] = "bytes"
    if partial:
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    return response


@login_required
@require_GET
def edit(request, pk):
    item = get_object_or_404(Entry, pk=pk, owner=request.user, app="market")
    return render(request, "listing.html", {"form": Listing(instance=item), "title": "Marketplace"})
