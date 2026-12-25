from datetime import datetime
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from django import forms
from django.core.paginator import Paginator
from django.db.models import Avg, Count
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from PIL import Image, ImageDraw

from .models import AppReview
from .packages import BUILDS

# Catalog identifiers are independent of the historical database key for listings.
CATALOG = {
    "browser": ("Browser", "/apps/browser/", "Navigare pe Windows și Android. În web ai acces la marcaje.", "#116b79"),
    "hub": ("Hub", "/", "Organizează aplicațiile și urmărește activitatea contului.", "#2352aa"),
    "id": ("ID", "/id/", "Profil, autentificare în doi pași și sesiuni active.", "#734fb2"),
    "chat": ("Chat", "/apps/chat/", "Mesaje, grupuri și apeluri directe.", "#08795e"),
    "mail": ("Mail", "/apps/mail/", "Ciorne și corespondență între membri.", "#a43f66"),
    "drive": ("Drive", "/apps/drive/", "Păstrează documente și fișiere în contul tău.", "#885615"),
    "shorts": ("Shorts", "/apps/shorts/", "Colecții video și clipuri din comunitate.", "#a53d45"),
    "marketplace": ("Marketplace", "/apps/market/", "Publică anunțuri, caută produse și citește evaluări.", "#126d51"),
    "ai": ("AI", "/apps/ai/", "Rezumă texte și păstrează instrucțiuni.", "#6745ac"),
    "market": ("Market", "/market/", "Descoperă și instalează aplicațiile Kaskader.", "#17559a"),
}


def product(slug):
    if slug not in CATALOG:
        raise Http404
    name, path, description, color = CATALOG[slug]
    return dict(slug=slug, name=name, path=path, description=description, color=color)


def builds():
    return [build for build in BUILDS if datetime.fromisoformat(build["expires"]) > timezone.now()]


@require_GET
def index(request):
    query = request.GET.get("q", "").strip()[:80]
    platform = request.GET.get("platform", "web")
    packages = builds()
    cards = []
    for slug in CATALOG:
        card = product(slug)
        if platform in ("windows", "android") and not (
            slug == "browser" and any(b["platform"] == platform for b in packages)
        ):
            continue
        if query.casefold() in ("Kaskader " + card["name"] + " " + card["description"]).casefold():
            cards.append(card)
    return render(request, "store.html", dict(title="Market", products=cards, query=query,
                                             platform=platform, packages=packages))


class ReviewForm(forms.ModelForm):
    class Meta:
        model = AppReview
        fields = ["stars", "text"]
        widgets = {"stars": forms.Select(choices=[(n, f"{n} / 5") for n in range(5, 0, -1)]),
                   "text": forms.Textarea}
        labels = {"stars": "Notă", "text": "Recenzie publică"}


@require_http_methods(["GET", "POST"])
def detail(request, slug):
    card = product(slug)
    reviews = AppReview.objects.filter(slug=slug, author__is_active=True)
    own = reviews.filter(author=request.user).first() if request.user.is_authenticated else None
    form = ReviewForm(request.POST if request.method == "POST" else None, instance=own)
    if request.method == "POST":
        if not request.user.is_authenticated:
            return HttpResponse(status=403)
        if request.POST.get("action") == "delete":
            reviews.filter(author=request.user).delete()
            return redirect(request.path)
        if form.is_valid():
            AppReview.objects.update_or_create(slug=slug, author=request.user, defaults=form.cleaned_data)
            return redirect(request.path)
    return render(request, "store.html", {
        "product": card, "title": card["name"], "form": form, "own": own,
        "packages": builds() if slug == "browser" else [],
        "stats": reviews.aggregate(mean=Avg("stars"), total=Count("id")),
        "entries": Paginator(reviews.select_related("author").order_by("-updated"), 10).get_page(request.GET.get("page")),
    })


@require_GET
def manifest(request, slug):
    card = product(slug)
    return JsonResponse({
        "id": f"/market/{slug}/", "name": "Kaskader " + card["name"], "short_name": card["name"],
        "start_url": card["path"], "scope": card["path"], "display": "standalone",
        "theme_color": card["color"], "background_color": "#0b1220", "lang": "ro",
        "icons": [{"src": f"/market/{slug}/{n}.png", "sizes": f"{n}x{n}", "type": "image/png"}
                  for n in (192, 512)],
    }, content_type="application/manifest+json")


@lru_cache(maxsize=20)
def icon_bytes(slug, size):
    canvas = Image.new("RGB", (size, size), product(slug)["color"])
    draw = ImageDraw.Draw(canvas)
    vertices = [(25, 20), (40, 20), (40, 45), (65, 20), (84, 20), (54, 50),
                (84, 80), (65, 80), (40, 55), (40, 80), (25, 80)]
    draw.polygon([(x*size//100, y*size//100) for x, y in vertices], fill="white")
    buffer = BytesIO()
    canvas.save(buffer, format="PNG")
    return buffer.getvalue()


@require_GET
def icon(request, slug, size):
    if size not in (192, 512):
        raise Http404
    return HttpResponse(icon_bytes(slug, size), content_type="image/png")


@require_GET
def preview(request, slug):
    card = product(slug)
    path = Path(__file__).parent / "previews" / (card["slug"] + ".jpg")
    return HttpResponse(path.read_bytes(), content_type="image/jpeg")
