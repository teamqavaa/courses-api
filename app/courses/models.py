# app/courses/models.py
import uuid
from decimal import Decimal
from django.db import models
from categories.models import Category
from tags.models import Tag


class Course(models.Model):
    LEVEL_CHOICES = [
        ("beginner", "Beginner"),
        ("intermediate", "Intermediate"),
        ("advanced", "Advanced"),
        ("all", "All"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("review", "Pending review"),  # soumis par l'instructeur, à valider par un admin
        ("published", "Published"),
    ]

    LANGUAGE_CHOICES = [
        ("english", "English"),
        ("french", "French"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    category = models.ForeignKey(
        Category,
        related_name="courses",
        on_delete=models.PROTECT
    )

    # Informations du créateur récupérées depuis le SSO (comme pour le Cart)
    user_id = models.CharField(
        max_length=255,
        db_index=True,
        verbose_name="User ID (sub)"
    )
    user_email = models.EmailField(
        verbose_name="User email"
    )
    user_roles = models.JSONField(
        default=list,
        verbose_name="User roles"
    )

    # Nom affiché du formateur, copié du claim "name" du token à la création du cours
    instructor_name = models.CharField(max_length=255, blank=True, verbose_name="Instructor name")

    title = models.CharField(max_length=255)
    slug = models.SlugField(unique=True, max_length=255, blank=True)
    subtitle = models.CharField(max_length=255, blank=True)
    description = models.TextField()

    prerequisites = models.TextField(blank=True, verbose_name="Prerequisites")
    target_audience = models.TextField(blank=True, verbose_name="Who is this course for?")

    language = models.CharField(max_length=50, choices=LANGUAGE_CHOICES, default="english")
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default="all")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    price = models.DecimalField(max_digits=10, decimal_places=2)

    discount_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00")
    )

    tags = models.ManyToManyField(Tag, related_name='courses', blank=True)

    thumbnail = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        help_text="Local path (e.g., /media/courses/img.png) or external URL (e.g., https://site.com/img.png)"
    )

    promo_video_url = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        help_text="External URL (YouTube, Vimeo, Cloudinary) or local path to video."
    )

    average_rating = models.FloatField(default=0.0)
    total_students = models.IntegerField(default=0)
    total_reviews = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    """institution name in database"""

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Course"
        verbose_name_plural = "Courses"

    def save(self, *args, **kwargs):
        if not self.slug:
            # Import ici : generate_slug importe Course
            from courses.generate_slug import generate_slug
            self.slug = generate_slug(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
