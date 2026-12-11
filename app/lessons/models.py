import uuid
from django.core.exceptions import ValidationError
from django.db import models


class Lesson(models.Model):
    """
    Modèle autonome représentant une Leçon.
    Agit comme l'enveloppe pédagogique rattachée à un Module.
    Le contenu vidéo est géré séparément dans la table `Video`.
    """

    class LessonType(models.TextChoices):
        VIDEO = 'VIDEO', 'Video'
        ARTICLE = 'ARTICLE', 'Article / Texte'
        DOCUMENT = 'DOCUMENT', 'Document (PDF, PPT...)'
        QUIZ = 'QUIZ', 'Quiz / Assessment'
        # Leçon pratique : pointe vers un lab autonome (toujours visible dans /labs)
        LAB = 'LAB', 'Lab pratique'

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Identifiant UUID"
    )
    module = models.ForeignKey(
        'modules.Module',  # Lazy reference vers le modèle Module
        on_delete=models.CASCADE,
        related_name='lessons',
        verbose_name="Module parent"
    )
    title = models.CharField(
        max_length=255,
        verbose_name="Lesson title"
    )
    slug = models.SlugField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="Slug"
    )
    description = models.TextField(
        blank=True,
        verbose_name="Lesson description / summary"
    )
    lesson_type = models.CharField(
        max_length=15,
        choices=LessonType.choices,
        default=LessonType.VIDEO,
        verbose_name="Lesson type"
    )

    # --- Contenu selon le type ---
    content = models.TextField(
        blank=True,
        default='',
        verbose_name="Contenu texte",
        help_text="Body of an ARTICLE / DOCUMENT lesson (text or Markdown)"
    )
    lab = models.ForeignKey(
        'lab.Lab',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='lessons',
        verbose_name="Lab pratique",
        help_text="Required for a LAB lesson; a lab in use cannot be deleted"
    )
    quiz = models.OneToOneField(
        'quizzes.Quiz',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lesson',
        verbose_name="Quiz",
        help_text="Quiz of a QUIZ lesson (optional: existing QUIZ lessons have none)"
    )

    # --- Métadonnées & Organisation ---
    duration_in_minutes = models.PositiveIntegerField(
        default=0,
        verbose_name="Estimated duration (minutes)"
    )
    order = models.PositiveIntegerField(
        default=1,
        verbose_name="Ordre d'affichage",
        help_text="Position of the lesson in the module (1, 2, 3...)"
    )

    # --- Contrôle d'Accès ---
    is_preview = models.BooleanField(
        default=False,
        verbose_name="Free preview",
        help_text="Makes this lesson viewable without enrolling"
    )
    is_published = models.BooleanField(
        default=True,
        verbose_name="Published",
        help_text="Hides the lesson from students when unchecked"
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
        verbose_name = "Lesson"
        verbose_name_plural = "Lessons"
        ordering = ['order']
        constraints = [  # noqa: RUF012
            models.UniqueConstraint(
                fields=['module', 'order'],
                name='unique_lesson_order_per_module'
            )
        ]

    def __str__(self):
        return f"Lesson {self.order}: {self.title}"

    def clean(self):
        """Une leçon LAB doit pointer vers un lab."""
        super().clean()
        if self.lesson_type == self.LessonType.LAB and not self.lab_id:
            raise ValidationError({'lab': "A LAB lesson must be linked to a lab."})
