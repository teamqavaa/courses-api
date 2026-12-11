# app/learning_points/models.py
import uuid
from django.db import models


class CourseLearningPoint(models.Model):
    """
    Modèle représentant un point d'apprentissage clé du cours (Key Takeaway).
    Il spécifie une notion précise ou un concept clé abordé dans le cours.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Identifiant UUID"
    )
    course = models.ForeignKey(
        'courses.Course',
        on_delete=models.CASCADE,
        related_name='learning_points',
        verbose_name="Course"
    )
    title = models.CharField(
        max_length=255,
        verbose_name="Learning point title",
        help_text="E.g. 'MVC architecture and separation of concerns'"
    )
    description = models.TextField(
        blank=True,
        verbose_name="Detailed description",
        help_text="More detailed explanation of what this point covers."
    )
    icon = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="FontAwesome / Lucide icon",
        help_text="UI icon name (e.g. 'lightbulb', 'book-open', 'cpu', 'layers')"
    )
    order = models.PositiveIntegerField(
        default=1,
        verbose_name="Ordre d'affichage"
    )
    is_published = models.BooleanField(
        default=True,
        verbose_name="Est visible"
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
        verbose_name = "Course learning point"
        verbose_name_plural = "Course learning points"
        ordering = ['order', 'created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['course', 'order'],
                name='unique_learning_point_order_per_course'
            )
        ]

    def __str__(self):
        return f"[{self.course.title}] Learning Point {self.order}: {self.title}"
