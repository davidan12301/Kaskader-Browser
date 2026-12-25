from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from .models import Entry, Profile, Rating


def published():
    return Entry.objects.filter(hidden=False, owner__is_active=True).filter(
        Q(app="market") | Q(app="shorts", publication="published", storedfile__isnull=False)
    )


def clips_for(user):
    visible = Q(owner=user) | Q(publication="published", hidden=False, owner__is_active=True)
    if user.is_staff:
        visible |= Q(publication__in=["pending", "published"])
    return Entry.objects.filter(visible, app="shorts", storedfile__isnull=False)


@login_required
@require_POST
def publication(request, pk):
    action = request.POST.get("action")
    clips = Entry.objects.filter(app="shorts", storedfile__isnull=False, pk=pk)
    if action == "submit":
        changed = clips.filter(owner=request.user, publication="private", hidden=False).update(publication="pending")
    elif action == "withdraw":
        changed = clips.filter(owner=request.user).update(publication="private", hidden=False)
    elif request.user.is_staff and action in ("approve", "reject"):
        changed = clips.filter(publication="pending", hidden=False).exclude(owner=request.user).update(
            publication="published" if action == "approve" else "private"
        )
    elif request.user.is_staff and action in ("hide", "restore", "dismiss"):
        item = get_object_or_404(clips.exclude(owner=request.user), publication="published")
        if action != "dismiss":
            item.hidden = action == "hide"
            item.save(update_fields=["hidden"])
        if action != "hide":
            item.reports.clear()
        return redirect("/apps/shorts/?review=1")
    else:
        return HttpResponse(status=403)
    if not changed:
        return HttpResponse(status=404)
    return redirect("/apps/shorts/?review=1" if action in ("approve", "reject")
                    else "/apps/shorts/")


@login_required
@require_http_methods(["GET", "POST"])
def member(request, username):
    owner = get_object_or_404(User, username=username, is_active=True)
    if request.method == "POST":
        if owner != request.user:
            return HttpResponse(status=403)
        try:
            bio = forms.CharField(max_length=240, required=False).clean(request.POST.get("bio"))
        except forms.ValidationError:
            return HttpResponse("Maximum 240 de caractere.", status=400)
        Profile.objects.update_or_create(user=owner, defaults={"bio": bio})
        return redirect(request.path)
    items = published().filter(owner=owner).order_by("-id")
    return render(request, "member.html", {
        "title": "Profil", "member": owner, "entries": Paginator(items, 12).get_page(request.GET.get("page")),
    })


@login_required
@require_http_methods(["GET", "POST"])
def discussion(request, pk):
    item = get_object_or_404(published().select_related("owner"), pk=pk)
    user = request.user
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "comment":
            try:
                body = forms.CharField(max_length=600).clean(request.POST.get("body"))
            except forms.ValidationError:
                return HttpResponse("Scrie între 1 și 600 de caractere.", status=400)
            item.comments.create(author=user, body=body)
        elif action == "remove":
            try:
                comment_id = forms.IntegerField(min_value=1, max_value=2**63-1).clean(request.POST.get("comment"))
            except forms.ValidationError:
                return HttpResponse(status=400)
            comments = item.comments.all()
            if not user.is_staff:
                comments = comments.filter(author=user)
            get_object_or_404(comments, pk=comment_id).delete()
        elif action in ("like", "unlike"):
            if action == "like":
                item.likes.add(user)
            else:
                item.likes.remove(user)
        elif action == "report" and user != item.owner:
            item.reports.add(user)
        elif action == "rate" and item.app == "market" and item.owner != user:
            score = request.POST.get("score")
            if score not in ("1", "2", "3", "4", "5"):
                return HttpResponse(status=400)
            Rating.objects.update_or_create(entry=item, author=user, defaults={"score": int(score)})
        else:
            return HttpResponse(status=403)
        return redirect(request.path)
    comments = item.comments.select_related("author").order_by("-id")
    return render(request, "discussion.html", {
        "title": "Discuție", "item": item, "liked": item.likes.filter(pk=user.pk).exists(),
        "stats": item.ratings.aggregate(average=Avg("score"), total=Count("pk")),
        "my_rating": item.ratings.filter(author=user).first(),
        "entries": Paginator(comments, 25).get_page(request.GET.get("page")),
    })
