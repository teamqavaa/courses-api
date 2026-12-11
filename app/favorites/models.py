from django.db import models

from courses.models import Course


class Favorite(models.Model):
    """Cours mis en favori par un utilisateur (sub du token SSO : aucun utilisateur stocké ici)."""

    user_id = models.CharField(max_length=255, db_index=True, verbose_name="User ID (sub)")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='favorites', verbose_name="Course")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Added on")

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Favourite"
        verbose_name_plural = "Favourites"
        constraints = [
            models.UniqueConstraint(fields=['user_id', 'course'], name='favorite_unique_user_course'),
        ]

    def __str__(self):
        return f"{self.user_id} → {self.course}"
