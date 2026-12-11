# app/videos/models.py
import uuid
from django.db import models


class Video(models.Model):
    """
    Modèle représentant la vidéo rattachée à une Leçon.
    Séparé du modèle Lesson pour isoler la gestion technique des flux et de l'hébergement.
    """

    class ProviderChoices(models.TextChoices):
        VIMEO = 'VIMEO', 'Vimeo'
        CLOUDFLARE = 'CLOUDFLARE', 'Cloudflare Stream'
        YOUTUBE = 'YOUTUBE', 'YouTube'
        BUNNY = 'BUNNY', 'Bunny CDN'
        S3_HLS = 'S3_HLS', 'AWS S3 / HLS (.m3u8)'
        OTHER = 'OTHER', 'Autre / URL direct'

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Identifiant UUID"
    )
    lesson = models.OneToOneField(
        'lessons.Lesson',
        on_delete=models.CASCADE,
        related_name='video',
        verbose_name="Lesson"
    )
    title = models.CharField(
        max_length=255,
        verbose_name="Video title"
    )
    provider = models.CharField(
        max_length=20,
        choices=ProviderChoices.choices,
        default=ProviderChoices.YOUTUBE,
        verbose_name="Hosting provider"
    )
    video_url = models.URLField(
        max_length=500,
        verbose_name="Video URL / HLS stream",
        help_text="Main playback URL or .m3u8 manifest"
    )
    external_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="ID Externe / Cloudflare UID",
        help_text="Video ID at the provider (e.g. Cloudflare UID or Vimeo ID)"
    )
    thumbnail_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        verbose_name="Thumbnail URL"
    )

    # --- Traçabilité ---
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Created at"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Last updated"
    )

    class Meta:
        verbose_name = "Video"
        verbose_name_plural = "Videos"

    def __str__(self):
        return f"Video: {self.title} (Lesson: {self.lesson.title})"
