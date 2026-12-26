"""Synchronize both WebRTC participants across Gunicorn workers."""
import json

from django.http import HttpResponse
from redis.exceptions import RedisError, WatchError

from .live import connection


def key(pk):
    return f"kaskader:call:{pk}"


def dispatch(user, target, transition):
    try:
        with connection() as client:
            for _ in range(3):
                with client.pipeline() as pipe:
                    try:
                        pipe.watch(key(user))
                        raw = pipe.get(key(user))
                        current = json.loads(raw) if raw else None
                        if current:
                            members = current["members"]
                        elif target:
                            members = [user, target]
                        else:
                            return transition({})
                        other = next(pk for pk in members if pk != user)
                        pipe.watch(key(other))
                        if pipe.get(key(other)) != raw:
                            return HttpResponse(status=409)
                        calls = {current["id"]: current} if current else {}
                        response = transition(calls)
                        if response.status_code != 200:
                            return response
                        updated = next(iter(calls.values()), None)
                        if updated:
                            updated.pop("expires", None)  # Process-local monotonic time is not portable.
                            data = json.dumps(updated).encode()
                            if data == raw:
                                return response  # Polling must not extend the lifetime.
                        pipe.multi()
                        if updated:
                            for pk in members:
                                pipe.set(key(pk), data, ex=1800 if updated["answer"] else 60)
                        else:
                            pipe.delete(*(key(pk) for pk in members))
                        pipe.execute()
                        return response
                    except WatchError:
                        continue
    except RedisError:
        return HttpResponse(status=503)
    return HttpResponse(status=409)
