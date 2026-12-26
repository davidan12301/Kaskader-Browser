from django.contrib.auth.models import User
from django.db import models


class Entry(models.Model):
    publication = models.CharField(max_length=12, default="private")
    likes = models.ManyToManyField(User, related_name="liked_entries", blank=True)
    external_to = models.EmailField(blank=True)
    delivery = models.CharField(max_length=12, blank=True)
    hidden = models.BooleanField(default=False)
    reports = models.ManyToManyField(User, related_name="reported_listings", blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    room = models.ForeignKey("Room", null=True, on_delete=models.CASCADE)
    subject = models.CharField(max_length=120, blank=True)
    read_by = models.ManyToManyField(User, related_name="read_messages")
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    recipient = models.ForeignKey(User, null=True, on_delete=models.CASCADE, related_name="received")
    app = models.CharField(max_length=16)
    body = models.CharField(max_length=4000)
    created = models.DateTimeField(auto_now_add=True)


class Profile(models.Model):
    bio = models.CharField(max_length=240, blank=True)
    pinned_apps = models.JSONField(default=list, blank=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    avatar = models.CharField(max_length=12, default="🌙")
    recovery = models.CharField(max_length=128, blank=True)
    factor = models.TextField(blank=True)
    pending = models.TextField(blank=True)
    last_step = models.BigIntegerField(default=-1)


class Device(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session = models.OneToOneField("sessions.Session", on_delete=models.CASCADE)
    browser = models.CharField(max_length=160)
    created = models.DateTimeField(auto_now_add=True)
    sync_digest = models.CharField(max_length=64, blank=True, db_index=True)
    sync_until = models.DateTimeField(null=True)


class Room(models.Model):
    name = models.CharField(max_length=60)
    members = models.ManyToManyField(User, related_name="chat_rooms")

    def __str__(self):
        return self.name


class StoredFile(models.Model):
    cloud_key = models.CharField(max_length=100, blank=True)
    cloud_bucket = models.CharField(max_length=63, blank=True)
    entry = models.OneToOneField(Entry, on_delete=models.CASCADE)
    size = models.PositiveIntegerField()
    data = models.BinaryField()


class Comment(models.Model):
    entry = models.ForeignKey(Entry, related_name="comments", on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.CharField(max_length=600)
    created = models.DateTimeField(auto_now_add=True)


class Rating(models.Model):
    entry = models.ForeignKey(Entry, related_name="ratings", on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    score = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["entry", "author"], name="one_rating_per_user"),
            models.CheckConstraint(condition=models.Q(score__range=(1, 5)), name="rating_range"),
        ]


class AppReview(models.Model):
    slug = models.SlugField()
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    stars = models.PositiveSmallIntegerField()
    text = models.CharField(max_length=500)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["slug", "author"], name="one_app_review"),
            models.CheckConstraint(condition=models.Q(stars__range=(1, 5)), name="app_stars_range"),
        ]


class ExternalLetter(models.Model):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE)
    mailbox = models.CharField(max_length=64)
    uid = models.PositiveBigIntegerField()
    sender = models.CharField(max_length=254)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    imported = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["recipient", "mailbox", "uid"],
                                               name="unique_inbound_uid")]
