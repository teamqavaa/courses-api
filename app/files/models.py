"""
Fichiers envoyés par les instructeurs (miniatures, documents, pièces jointes), stockés en base :
le disque de Cloud Run est éphémère, un fichier écrit dans MEDIA_ROOT disparaît au redémarrage.
"""
import uuid

from django.db import models


class StoredFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, verbose_name='File name')
    content_type = models.CharField(max_length=100, verbose_name='Content type')
    size = models.PositiveIntegerField(verbose_name='Size (bytes)')
    data = models.BinaryField(verbose_name='Content')
    kind = models.CharField(max_length=20, verbose_name='Kind')
    owner_id = models.CharField(max_length=255, blank=True, verbose_name='Uploaded by (SSO sub)')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Uploaded at')

    class Meta:
        verbose_name = 'Stored file'
        verbose_name_plural = 'Stored files'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} ({self.size} bytes)'
