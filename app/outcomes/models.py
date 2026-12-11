# app/courses/models/outcome.py
import uuid
from django.db import models


class CourseOutcome(models.Model):
    """
    Modèle représentant un objectif pédagogique / acquis d'apprentissage (Course Outcome).
    Il décrit les compétences, savoir-faire ou connaissances que l'étudiant
    acquiert après avoir suivi le cours.
    """

    class OutcomeCategory(models.TextChoices):
        SKILL = 'SKILL', 'Practical skill'
        KNOWLEDGE = 'KNOWLEDGE', 'Theoretical knowledge'
        TOOL = 'TOOL', 'Maitrise d\'outil / logiciel'
        CERTIFICATION = 'CERTIFICATION', 'Certification preparation'
        OTHER = 'OTHER', 'Autre'

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Identifiant UUID"
    )
    course = models.ForeignKey(
        'courses.Course',
        on_delete=models.CASCADE,
        related_name='outcomes',
        verbose_name="Course"
    )
    description = models.TextField(
        verbose_name="Description de l'objectif",
        help_text="E.g. 'Build a secure REST API with Django REST Framework'"
    )
    category = models.CharField(
        max_length=20,
        choices=OutcomeCategory.choices,
        default=OutcomeCategory.SKILL,
        verbose_name="Learning category"
    )
    icon = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="FontAwesome / Lucide icon",
        help_text="Icon name shown by the front end (e.g. 'check-circle', 'code', 'database')"
    )
    order = models.PositiveIntegerField(
        default=1,
        verbose_name="Ordre d'affichage",
        help_text="Position in the course's outcome list (1, 2, 3...)"
    )
    is_highlighted = models.BooleanField(
        default=False,
        verbose_name="Mettre en avant",
        help_text="Show this outcome first or as the main badge"
    )
    is_published = models.BooleanField(
        default=True,
        verbose_name="Est visible",
        help_text="Permet de masquer temporairement un objectif"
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
        verbose_name = "Course outcome"
        verbose_name_plural = "Course outcomes"
        ordering = ['order', 'created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['course', 'order'],
                name='unique_outcome_order_per_course'
            )
        ]

    def __str__(self):
        return f"[{self.course.title}] Outcome {self.order}: {self.description[:50]}"
