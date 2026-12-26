"""Read a dedicated INBOX on demand, independently of HTTP workers."""
import hashlib
import imaplib
import os
import ssl
from email import policy
from email.parser import BytesParser

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from ecosystem.models import ExternalLetter

LIMIT = 512 * 1024


def clean(value):
    return str(value or "").replace("\x00", "").encode("utf-8", "replace").decode()


def parse(raw):
    if len(raw) > LIMIT:
        return {"sender": "", "subject": "Mesaj peste 512 KiB", "body": "Consultă originalul în căsuța sursă."}
    try:
        message = BytesParser(policy=policy.default).parsebytes(raw)
        part = message.get_body(preferencelist=("plain",))
        body = clean(part.get_content()) if part else "Mesaj fără versiune text. Consultă căsuța sursă."
        return {"sender": clean(message["From"])[:254], "subject": clean(message["Subject"])[:200],
                "body": body[:16000] + ("… [text scurtat]" if len(body) > 16000 else "")}
    except (ValueError, LookupError, RecursionError, TypeError):
        return {"sender": "", "subject": "Format necunoscut", "body": "Consultă căsuța sursă."}


def sync(client, owner, host, account):
    if client.select("INBOX", readonly=True)[0] != "OK":
        raise CommandError("INBOX indisponibil.")
    validity = int(client.response("UIDVALIDITY")[1][0])
    mailbox = hashlib.sha256(f"{host}\0{account}\0{validity}".encode()).hexdigest()
    letters = ExternalLetter.objects.filter(recipient=owner, mailbox=mailbox)
    last = letters.order_by("-uid").values_list("uid", flat=True).first() or 0
    status, data = client.uid("SEARCH", None, "UID", f"{last + 1}:*")
    if status != "OK":
        raise CommandError("Căutarea IMAP a eșuat.")
    count = 0
    for uid in sorted({int(item) for item in data[0].split() if int(item) > last})[:50]:
        status, parts = client.uid("FETCH", str(uid), f"(BODY.PEEK[]<0.{LIMIT + 1}>)")
        if status != "OK" or not parts or not isinstance(parts[0], tuple):
            raise CommandError("Citire IMAP incompletă.")
        _, created = ExternalLetter.objects.get_or_create(
            recipient=owner, mailbox=mailbox, uid=uid, defaults=parse(parts[0][1]))
        count += int(created)
    return count


class Command(BaseCommand):
    help = "Importă maximum 50 de mesaje IMAP pentru un cont staff configurat explicit."

    def handle(self, *args, **options):
        try:
            host, account, password, recipient = (
                os.environ["KASKADER_IMAP_" + name] for name in ("HOST", "USER", "PASSWORD", "OWNER_ID"))
            if not all((host, account, password, recipient)):
                raise ValueError
            owner = User.objects.get(pk=int(recipient), is_staff=True, is_active=True)
            with imaplib.IMAP4_SSL(host, 993, ssl_context=ssl.create_default_context(), timeout=10) as client:
                client.login(account, password)
                count = sync(client, owner, host, account)
        except (KeyError, ValueError, TypeError, IndexError, OSError, imaplib.IMAP4.error, User.DoesNotExist):
            raise CommandError("Verifică setările IMAP, conexiunea și contul staff.") from None
        self.stdout.write(f"Mesaje importate: {count}")
