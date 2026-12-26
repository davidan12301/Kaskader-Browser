"""Optional transports. No network requests during initialization."""
import os
import secrets
from contextlib import closing

from cryptography.fernet import Fernet, InvalidToken
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.mail import EmailMessage
from django.core.mail.backends.smtp import EmailBackend
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Entry


def smtp_allowed(user):
    return user.is_staff and all(os.getenv("KASKADER_SMTP_" + key) for key in (
        "HOST", "USER", "PASSWORD", "FROM", "RECIPIENTS"
    ))


def submit(draft, address):
    sender = forms.EmailField().clean(os.environ["KASKADER_SMTP_FROM"])
    backend = EmailBackend(
        host=os.environ["KASKADER_SMTP_HOST"], port=587, use_tls=True, use_ssl=False,
        username=os.environ["KASKADER_SMTP_USER"], password=os.environ["KASKADER_SMTP_PASSWORD"],
        timeout=10,
    )
    return EmailMessage(draft.subject, draft.body, sender, [address], connection=backend).send()


@login_required
@require_POST
def external_mail(request, pk):
    if not smtp_allowed(request.user) or request.POST.get("confirm") != "yes":
        return HttpResponse(status=403)
    drafts = Entry.objects.filter(owner=request.user, app="mail", recipient=None, delivery="")
    draft = get_object_or_404(drafts, pk=pk)
    try:
        address = forms.EmailField(max_length=254).clean(request.POST.get("address"))
    except forms.ValidationError:
        return HttpResponse("Adresă invalidă.", status=400)
    allowed = {item.strip() for item in os.environ["KASKADER_SMTP_RECIPIENTS"].split(",")}
    if address not in allowed:
        return HttpResponse("Destinatar neautorizat.", status=403)
    # Reserve before SMTP. A lost reply must never trigger a second submission.
    if not drafts.filter(pk=pk).update(delivery="pending", external_to=address):
        return HttpResponse(status=409)
    try:
        accepted = submit(draft, address) == 1
    except (OSError, ValueError, forms.ValidationError):
        accepted = False
    Entry.objects.filter(pk=pk).update(delivery="accepted" if accepted else "unknown",
                                       created=timezone.now())
    return redirect("/apps/mail/")


class StorageError(Exception):
    pass


def cloud_enabled():
    return bool(os.getenv("KASKADER_DRIVE_BUCKET") and os.getenv("KASKADER_DRIVE_KEY"))


def storage_client():
    import boto3
    from botocore.config import Config
    return boto3.client("s3", config=Config(
        connect_timeout=4, read_timeout=10, retries={"max_attempts": 1},
        ignore_configured_endpoint_urls=True,
    ))


def decrypt_copy(file, token):
    try:
        data = Fernet(os.environ["KASKADER_DRIVE_KEY"]).decrypt(bytes(token))
    except (KeyError, InvalidToken, ValueError) as exc:
        raise StorageError from exc
    prefix = file.cloud_key.encode() + b"\0"
    if not file.cloud_key or not data.startswith(prefix) or len(data) != len(prefix) + file.size:
        raise StorageError
    return data[len(prefix):]


def cloud_transfer(file, action, payload=None):
    if not cloud_enabled():
        raise StorageError
    from botocore.exceptions import BotoCoreError, ClientError
    bucket = os.environ["KASKADER_DRIVE_BUCKET"]
    if action != "put" and (file.cloud_bucket != bucket or not file.cloud_key):
        raise StorageError
    try:
        cipher = Fernet(os.environ["KASKADER_DRIVE_KEY"])
        if action == "put":
            file.cloud_key = "kaskader/drive/" + secrets.token_hex(24)
            file.cloud_bucket = bucket
        # Bind ciphertext to the database record's unique object name.
        prefix = file.cloud_key.encode() + b"\0"
        args = {"Bucket": bucket, "Key": file.cloud_key}
        with closing(storage_client()) as client:
            if action == "put":
                token = cipher.encrypt(prefix + payload)
                client.put_object(**args, Body=token,
                                  ServerSideEncryption="AES256", IfNoneMatch="*")
                return token
            elif action in ("get", "copy"):
                with closing(client.get_object(**args)["Body"]) as stream:
                    token = stream.read(2 * 1024 * 1024)
                data = decrypt_copy(file, token)
                return token if action == "copy" else data
            elif action == "delete":
                client.delete_object(**args)
            else:
                raise StorageError
    except (BotoCoreError, ClientError, OSError, ValueError, InvalidToken) as exc:
        raise StorageError from exc
