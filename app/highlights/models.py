# app/highlights/models.py
import uuid
from django.db import models


class CourseHighlight(models.Model):
    """
    Modèle représentant un point fort / avantage clé du cours (Course Highlight).
    Exemples : 'Accès illimité 24/7', 'Projet pratique inclus', 'Accompagnement 1-on-1'.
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
        related_name='highlights',
        verbose_name="Course"
    )
    title = models.CharField(
        max_length=255,
        verbose_name="Highlight title",
        help_text="E.g. 'Certificate of completion'"
    )
    description = models.TextField(
        blank=True,
        verbose_name="Detailed description",
        help_text="E.g. 'Issued automatically after all lessons'"
    )
    icon = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="FontAwesome / Lucide icon",
        help_text="UI icon name (e.g. 'award', 'clock', 'infinity', 'shield-check')"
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
        verbose_name = "Course highlight"
        verbose_name_plural = "Course highlights"
        ordering = ['order', 'created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['course', 'order'],
                name='unique_highlight_order_per_course'
            )
        ]

    def __str__(self):
        return f"[{self.course.title}] Highlight {self.order}: {self.title}"
