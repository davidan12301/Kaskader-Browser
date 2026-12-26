from unittest import skipUnless
import secrets
from django.conf import settings
from django.core.cache import cache, caches
from django.test import Client, TestCase

from ecosystem.models import Device


@skipUnless(settings.SETTINGS_MODULE == "shared_id.settings", "Requires shared ID profile")
class SharedIdentity(TestCase):
    def setUp(self):
        self.host = settings.ALLOWED_HOSTS[0]
        self.phone = Client(HTTP_HOST=self.host, HTTP_USER_AGENT="phone", enforce_csrf_checks=True)
        self.pc = Client(HTTP_HOST=self.host, HTTP_USER_AGENT="pc", enforce_csrf_checks=True)

    def post(self, client, path, **fields):
        client.get(path if path.startswith(("/login/", "/register/")) else "/id/", secure=True)
        fields["csrfmiddlewaretoken"] = client.cookies[settings.CSRF_COOKIE_NAME].value
        return client.post(path, fields, secure=True, HTTP_ORIGIN=f"https://{self.host}")

    def test_two_sessions(self):
        password = secrets.token_urlsafe(32)
        response = self.post(self.pc, "/register/", username="member", password1=password, password2=password)
        self.assertEqual(response.url, "/login/")
        for client in (self.pc, self.phone):
            result = self.post(client, "/login/", username="member", password=password)
            self.assertEqual(result.url, "/")
            cookie = result.cookies[settings.SESSION_COOKIE_NAME]
            self.assertTrue(cookie["secure"] and cookie["httponly"])
            self.assertContains(client.get("/", secure=True), "member")
        pk = Device.objects.get(browser="phone").pk
        self.assertEqual(self.post(self.pc, f"/id/revoke/{pk}/").status_code, 302)
        self.assertEqual(self.phone.get("/", secure=True).status_code, 302)
        self.assertEqual(self.pc.get("/", secure=True).status_code, 200)

    def test_boundaries(self):
        self.assertEqual(self.pc.get("/").url, f"https://{self.host}/")
        self.assertEqual(self.pc.get("/", secure=True, HTTP_HOST="other.invalid").status_code, 400)
        self.assertEqual(self.pc.post("/login/", secure=True).status_code, 403)
        key = secrets.token_hex()
        cache.set(key, 1, 30)
        self.assertEqual(caches.create_connection("default").incr(key), 2)
        self.assertEqual(cache.get(key), 2)

    def test_live_chat(self):
        from django.contrib.auth.models import User
        from ecosystem.models import Room
        from shared_id.live import connection
        from django.test import Client

        alice, bob, dan = [User.objects.create_user(name) for name in ("alice", "bob", "dan")]
        sender = Client(HTTP_HOST=self.host)
        receiver = Client(HTTP_HOST=self.host)
        self.assertEqual(receiver.get("/chat/events/", secure=True).status_code, 302)
        sender.force_login(alice)
        receiver.force_login(bob)
        room = Room.objects.create(name="Private")
        room.members.add(alice, bob)
        response = receiver.get("/chat/events/", secure=True)
        events = iter(response.streaming_content)
        self.assertEqual(next(events), b"data: refresh\n\n")
        with connection() as redis, redis.pubsub() as outsider:
            outsider.subscribe(f"kaskader:chat:{dan.pk}")
            self.assertIsNotNone(outsider.get_message(timeout=2))
            for target in ({"recipient": "bob"}, {"room": room.pk}):
                with self.captureOnCommitCallbacks(execute=True):
                    result = sender.post("/apps/chat/", {**target, "body": "private"}, secure=True)
                    self.assertEqual(result.status_code, 302)
                self.assertEqual(next(events), b"data: refresh\n\n")
                self.assertIsNone(outsider.get_message(timeout=0.1))
            receiver.logout()
            redis.publish(f"kaskader:chat:{bob.pk}", "refresh")
            self.assertIn(b"event: expired", next(events))
            self.assertIsNone(next(events, None))

    def test_shared_calls(self):
        from django.contrib.auth.models import User
        from unittest.mock import patch
        prefix = secrets.token_hex(16)
        def key(pk):
            return f"test:{prefix}:{pk}"
        from .live import connection

        users = [User.objects.create_user(name) for name in ("alice", "bob", "dan")]
        clients = [Client(HTTP_HOST=self.host) for user in users]
        for client, user in zip(clients, users):
            client.force_login(user)

        def signal(index, action, **data):
            return clients[index].post("/chat/signal/", {"action": action, **data}, secure=True)

        with patch("shared_id.calls.key", key), connection() as redis:
            keys = [key(u.pk) for u in users]
            try:
                call = signal(0, "offer", to="bob", sdp="v=0 offer", video="1").json()
                self.assertTrue(0 < redis.ttl(keys[0]) <= 60)
                self.assertEqual(signal(1, "poll").json()["sdp"], "v=0 offer")
                self.assertEqual(signal(2, "poll").json(), {})
                self.assertEqual(signal(2, "offer", to="bob", sdp="v=0 other").status_code, 409)
                self.assertEqual(signal(2, "end", id=call["id"]).status_code, 404)
                self.assertEqual(signal(1, "answer", id=call["id"], sdp="v=0 answer").status_code, 200)
                self.assertEqual(signal(0, "poll").json()["sdp"], "v=0 answer")
                self.assertTrue(60 < redis.ttl(keys[1]) <= 1800)
                self.assertEqual(signal(0, "end", id=call["id"]).status_code, 200)
                self.assertEqual(redis.exists(*keys), 0)
            finally:
                redis.delete(*keys)
