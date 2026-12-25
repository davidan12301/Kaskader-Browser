from django.contrib.auth.models import User
from django.db import models


class Entry(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    recipient = models.ForeignKey(User, null=True, on_delete=models.CASCADE, related_name="received")
    app = models.CharField(max_length=16)
    body = models.CharField(max_length=4000)
    created = models.DateTimeField(auto_now_add=True)
