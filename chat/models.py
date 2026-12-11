from django.db import models
from django.contrib.auth.models import User


def dm_room_id(user_a, user_b):
    ids = sorted([user_a.id, user_b.id])
    return f"dm-{ids[0]}-{ids[1]}"


class DirectMessage(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_dms')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_dms')
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
