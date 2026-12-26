from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.utils import timezone
from django.db.models import Sum, Exists, OuterRef
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_GET, require_POST

from .chat_media import attachment as parse_attachment
from .integrations import cloud_transfer, decrypt_copy, StorageError
from .models import Entry, Room, StoredFile


def recipient_field():
    return forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True), to_field_name="username",
        widget=forms.TextInput, label="Destinatar · Kaskader ID",
    )


class RoomChoice(forms.ModelChoiceField):
    def label_from_instance(self, room):
        return f"{room.name} · #{room.pk}"


class ChatForm(forms.Form):
    body = forms.CharField(label="Mesaj", widget=forms.Textarea, max_length=4000, required=False)
    attachment = forms.FileField(label="Fotografie sau mesaj vocal · 4 MiB", required=False,
                                 widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,audio/webm"}))

    def __init__(self, user, data, files=None):
        super().__init__(data, files)
        self.fields["recipient"] = recipient_field()
        self.fields["recipient"].required = False
        self.fields["room"] = RoomChoice(
            queryset=user.chat_rooms.all(), required=False, label="Grup",
            empty_label="Mesaj direct",
        )
        self.order_fields(["recipient", "room", "body"])

    def clean(self):
        values = super().clean()
        if bool(values.get("room")) == bool(values.get("recipient")):
            raise forms.ValidationError("Alege un grup sau scrie un singur destinatar.")
        if not values.get("body") and not values.get("attachment"):
            raise forms.ValidationError("Scrie un mesaj sau atașează un fișier.")
        if values.get("attachment"):
            values["attachment"] = parse_attachment(values["attachment"])
        return values


class GroupForm(forms.Form):
    name = forms.CharField(max_length=60, label="Numele grupului")
    members = forms.CharField(max_length=660, label="Identificatori separați prin virgulă")


@login_required
@require_POST
@transaction.atomic
def create_room(request):
    form = GroupForm(request.POST)
    if not form.is_valid():
        return HttpResponse("Completează numele și membrii.", status=400)
    names = {name.strip() for name in form.cleaned_data["members"].split(",")}
    names.add(request.user.username)
    members = User.objects.filter(username__in=names, is_active=True)
    if not 2 <= len(names) <= 20 or members.count() != len(names):
        return HttpResponse("Alege între 2 și 20 de membri activi, inclusiv tu.", status=400)
    room = Room.objects.create(name=form.cleaned_data["name"])
    room.members.set(members)
    return redirect("/apps/chat/")


def unread(entries, user):
    return entries.exclude(owner=user).exclude(read_by=user)


def feed(entries, user, page):
    entries = entries.annotate(is_read=Exists(user.read_messages.filter(pk=OuterRef("pk"))))
    return {
        "entries": Paginator(entries.select_related("owner", "recipient", "room").order_by("-created", "-id"), 50).get_page(page),
        "unread": unread(entries, user).count(),
    }


@login_required
@require_POST
def deliver(request, pk):
    draft = get_object_or_404(Entry, pk=pk, owner=request.user, app="mail", recipient=None, delivery="")
    try:
        target = recipient_field().clean(request.POST.get("recipient"))
    except forms.ValidationError:
        return HttpResponse("Destinatar indisponibil.", status=400)
    if not Entry.objects.filter(pk=draft.pk, recipient=None, delivery="").update(recipient=target, created=timezone.now()):
        return HttpResponse(status=409)
    return redirect("/apps/mail/")


MIB = 1024 * 1024


@login_required
@require_POST
@transaction.atomic
def upload(request):
    if int(request.META.get("CONTENT_LENGTH") or 0) > MIB + 65536:
        return HttpResponse("Fișier prea mare.", status=413)
    document = request.FILES.get("file")
    if not document or not document.size or document.size > MIB:
        return HttpResponse("Alege un fișier nevid de cel mult 1 MiB.", status=400)
    User.objects.select_for_update().get(pk=request.user.pk)
    used = StoredFile.objects.filter(entry__owner=request.user, entry__app="drive").aggregate(total=Sum("size"))["total"] or 0
    if used + document.size > 10 * MIB:
        return HttpResponse("Cota de 10 MiB este depășită.", status=413)
    item = Entry.objects.create(owner=request.user, app="drive", body=document.name)
    file = StoredFile(entry=item, size=document.size, data=b"")
    mode = request.POST.get("cloud", "")
    if mode not in ("", "yes", "both"):
        transaction.set_rollback(True)
        return HttpResponse(status=400)
    if mode:
        try:
            token = cloud_transfer(file, "put", document.read())
            if mode == "both":
                file.data = token
        except StorageError:
            transaction.set_rollback(True)
            return HttpResponse("Stocare cloud indisponibilă. Verifică setările.", status=503)
    else:
        file.data = document.read()
    file.save()
    return redirect("/apps/drive/")


@login_required
@require_GET
def download(request, pk, recovery=False):
    file = get_object_or_404(StoredFile.objects.select_related("entry"), entry_id=pk,
                             entry__owner=request.user, entry__app="drive")
    try:
        if recovery:
            if not file.cloud_key or not file.data:
                return HttpResponse(status=404)
            payload = decrypt_copy(file, file.data)
        else:
            payload = cloud_transfer(file, "get") if file.cloud_key else file.data
    except StorageError:
        return HttpResponse("Fișier cloud indisponibil.", status=503)
    response = HttpResponse(payload, content_type="application/octet-stream")
    response["Content-Disposition"] = content_disposition_header(True, file.entry.body)
    return response


@login_required
@require_POST
def remove_file(request, pk):
    file = get_object_or_404(StoredFile, entry_id=pk, entry__owner=request.user, entry__app="drive")
    if file.cloud_key:
        try:
            cloud_transfer(file, "delete")
        except StorageError:
            return HttpResponse("Ștergerea nu a fost confirmată.", status=503)
    file.entry.delete()
    return redirect("/apps/drive/")


@login_required
@require_POST
def recovery_copy(request, pk):
    files = StoredFile.objects.filter(entry_id=pk, entry__owner=request.user,
                                      entry__app="drive").exclude(cloud_key="")
    file = get_object_or_404(files)
    action = request.POST.get("action")
    if action == "save":
        if not file.data:
            try:
                token = cloud_transfer(file, "copy")
            except StorageError:
                return HttpResponse("Copia nu a putut fi verificată.", status=503)
            if not files.filter(pk=file.pk, cloud_key=file.cloud_key, data=b"").update(data=token):
                return HttpResponse(status=409)
    elif action == "remove":
        files.filter(pk=file.pk).update(data=b"")
    else:
        return HttpResponse(status=400)
    return redirect("/apps/drive/")
