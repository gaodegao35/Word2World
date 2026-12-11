from django.db import models
from django.contrib.auth.models import User


class PostImageAttachment(models.Model):
    name = models.CharField(max_length=255, blank=True)
    file = models.ImageField(upload_to='attachments/%Y/%m/')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name or str(self.pk)


class PostMediaAttachment(models.Model):
    TYPE_VIDEO = 'video'
    TYPE_AUDIO = 'audio'
    TYPE_CHOICES = [
        (TYPE_VIDEO, 'Video'),
        (TYPE_AUDIO, 'Audio'),
    ]

    name = models.CharField(max_length=255, blank=True)
    file = models.FileField(upload_to='attachments/%Y/%m/')
    media_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name or str(self.pk)


class Post(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posts')
    content = models.TextField()
    language = models.CharField(max_length=100, default='en', help_text='Comma-separated language codes')
    image_attachments = models.ManyToManyField(PostImageAttachment, blank=True, related_name='posts')
    media_attachments = models.ManyToManyField(PostMediaAttachment, blank=True, related_name='posts')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('post_detail', args=[self.id])

    def language_codes(self):
        if not self.language:
            return []
        return [code.strip() for code in self.language.split(',') if code.strip()]


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class PostLike(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['post', 'user']
