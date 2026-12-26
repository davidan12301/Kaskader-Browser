"""Bounded event streams. Only the normal authenticated feed returns content."""
import time
from threading import BoundedSemaphore

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.sessions.models import Session
from django.http import StreamingHttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from redis import Redis, RedisError

# Reserve four threads in each worker for regular HTTP requests.
slots = BoundedSemaphore(8)


def connection():
    return Redis.from_url(settings.CACHES["default"]["LOCATION"], socket_timeout=3,
                          socket_connect_timeout=2)


def publish(users):
    with connection() as client, client.pipeline(transaction=False) as pipe:
        for pk in users:
            pipe.publish(f"kaskader:chat:{pk}", "refresh")
        pipe.execute()


def stream(user_id, session_key):
    if not slots.acquire(blocking=False):
        yield "event: fallback\ndata: busy\n\n"
        return
    try:
        with connection() as client, client.pubsub() as sub:
            sub.subscribe(f"kaskader:chat:{user_id}")
            end = time.monotonic() + 25
            while time.monotonic() < end:
                event = sub.get_message(timeout=2)
                if not event:
                    continue
                if not Session.objects.filter(pk=session_key, expire_date__gt=timezone.now()).exists():
                    yield "event: expired\ndata: logout\n\n"
                    return
                yield "data: refresh\n\n"
    except RedisError:
        yield "event: fallback\ndata: unavailable\n\n"
    finally:
        slots.release()


@login_required
@require_GET
def events(request):
    return StreamingHttpResponse(stream(request.user.pk, request.session.session_key),
                                 content_type="text/event-stream", headers={"X-Accel-Buffering": "no"})
