import re
from decimal import Decimal
from rest_framework import serializers

from core.video_urls import validate_video_url
from files.services import file_url, store_upload, validate_image

from courses import publishing
from courses.models import Course
from categories.models import Category
from categories.serializers import CategorySerializer
from tags.models import Tag
from tags.serializers import TagSerializer

# Imports des sérialiseurs des relations associées
from highlights.serializers import CourseHighlightDetailSerializer
from learning_points.serializers import CourseLearningPointDetailSerializer
from outcomes.serializers import CourseOutcomeDetailSerializer
from modules.serializers import ModuleDetailSerializer
from resources.serializers import ResourceDetailSerializer
from enrollments.models import Enrollment


TITLE_MAX = 120
SUBTITLE_MAX = 200
DESCRIPTION_MAX = 5000
LONG_TEXT_MAX = 2000


class HybridFileField(serializers.FileField):
    def to_internal_value(self, data):
        if isinstance(data, str):
            return data
        return super().to_internal_value(data)

    def to_representation(self, value):
        if not value:
            return None
        return str(value)


class MultilineCharField(serializers.CharField):
    """
    Multi-line text whose line breaks count as one character
    """

    def to_internal_value(self, data: object) -> str:
        """
        This function turns each two-character line break into one before the length is checked
        """
        # Un formulaire envoie « \r\n » pour un retour à la ligne que le compteur du front compte une seule fois
        return super().to_internal_value(data).replace('\r\n', '\n')


class CourseSerializer(serializers.ModelSerializer):
    # --- Relations en Lecture (GET) ---
    category_details = CategorySerializer(source="category", read_only=True)
    tags_details = TagSerializer(source="tags", many=True, read_only=True)

    # Relations imbriquées liées au cours (correction : suppression des arguments source redondants)
    highlights = CourseHighlightDetailSerializer(many=True, read_only=True)
    learning_points = CourseLearningPointDetailSerializer(many=True, read_only=True)
    outcomes = CourseOutcomeDetailSerializer(many=True, read_only=True)
    modules = ModuleDetailSerializer(many=True, read_only=True)
    resources = ResourceDetailSerializer(many=True, read_only=True)

    # Statut d'inscription dynamique pour l'utilisateur connecté
    is_enrolled = serializers.SerializerMethodField()

    # --- Relations en Écriture (POST/PUT/PATCH) ---
    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), write_only=True
    )
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(), many=True, required=False, write_only=True
    )

    thumbnail = HybridFileField(required=False, allow_null=True)
    promo_video_url = serializers.CharField(required=False, allow_null=True, allow_blank=True, max_length=500)

    # Longueurs maximales (mêmes limites affichées par le formulaire du front)
    title = serializers.CharField(max_length=TITLE_MAX)
    subtitle = serializers.CharField(max_length=SUBTITLE_MAX, required=False, allow_blank=True)
    description = MultilineCharField(max_length=DESCRIPTION_MAX)
    prerequisites = MultilineCharField(max_length=LONG_TEXT_MAX, required=False, allow_blank=True)
    target_audience = MultilineCharField(max_length=LONG_TEXT_MAX, required=False, allow_blank=True)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"))
    discount_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False, default=Decimal("0.00")
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "user_id",
            "user_email",
            "user_roles",
            "instructor_name",
            "title",
            "slug",
            "subtitle",
            "description",
            "prerequisites",
            "target_audience",
            "language",
            "level",
            "status",
            "category",
            "category_details",
            "tags",
            "tags_details",
            "highlights",
            "learning_points",
            "outcomes",
            "modules",
            "resources",
            "price",
            "discount_price",
            "thumbnail",
            "promo_video_url",
            "average_rating",
            "total_students",
            "total_reviews",
            "is_enrolled",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "slug",
            "user_id",
            "user_email",
            "user_roles",
            "instructor_name",
            "average_rating",
            "total_students",
            "total_reviews",
            "is_enrolled",
            "created_at",
            "updated_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Email et rôles du formateur : réservés à son propriétaire et aux administrateurs
        user = getattr(self.context.get("request"), "user", None)
        is_manager = getattr(user, "is_admin", False) or (
            getattr(user, "is_authenticated", False) and str(user.id) == instance.user_id
        )
        if not is_manager:
            data.pop("user_email", None)
            data.pop("user_roles", None)
            # Apprenants et visiteurs : modules, leçons et ressources en brouillon masqués
            data["modules"] = [
                {**module, "lessons": [
                    {**lesson, "resources": [r for r in lesson.get("resources", []) if r.get("is_published")]}
                    for lesson in module.get("lessons", []) if lesson.get("is_published")
                ]}
                for module in data.get("modules", []) if module.get("is_published")
            ]
            for module in data["modules"]:
                module["lessons_count"] = len(module["lessons"])
            data["resources"] = [r for r in data.get("resources", []) if r.get("is_published")]
        return data

    def get_is_enrolled(self, obj) -> bool:
        request = self.context.get("request")
        if not request:
            return False

        current_user_id = getattr(request, "user_id", None)
        if (
            not current_user_id
            and hasattr(request, "user")
            and request.user.is_authenticated
        ):
            current_user_id = getattr(request.user, "sub", None) or str(request.user.id)

        if not current_user_id:
            return False

        return Enrollment.objects.filter(user_id=current_user_id, course=obj).exists()

    def validate(self, data):
        price = data.get("price")
        discount_price = data.get("discount_price", Decimal("0.00"))

        if price is not None and discount_price > price:
            raise serializers.ValidationError(
                {
                    "discount_price": "The discount price cannot be greater than the original price."
                }
            )
        return data

    def _is_valid_url_or_path(self, value):
        if not value:
            return True
        url_pattern = re.compile(
            r"^(?:http|ftp)s?://"
            r"(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|"
            r"localhost|"
            r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"
            r"(?::\d+)?"
            r"(?:/?|[/?]\S+)$",
            re.IGNORECASE,
        )
        return bool(url_pattern.match(value) or value.startswith("/"))

    def validate_thumbnail(self, value):
        if value is not None and not isinstance(value, str):
            # Fichier : type réel et taille vérifiés ici pour que l'erreur s'affiche sous le champ
            validate_image(value)
            value.seek(0)
            return value
        if value and not self._is_valid_url_or_path(value):
            raise serializers.ValidationError(
                "The thumbnail must be a valid file upload, URL, or local path."
            )
        return value

    def validate_promo_video_url(self, value):
        # Vidéo de présentation : lien YouTube ou Vimeo (les vidéos ne sont pas hébergées par Ignite)
        if not value or not value.strip():
            return None
        return validate_video_url(value)

    def _handle_file_upload(self, validated_data, field_name, subfolder):
        # Miniature envoyée : type et taille vérifiés, contenu stocké en base (disque Cloud Run éphémère)
        file_obj = validated_data.get(field_name)
        if file_obj and not isinstance(file_obj, str):
            request = self.context.get("request")
            owner = getattr(getattr(request, "user", None), "id", "") if request else ""
            stored = store_upload(file_obj, "image", owner_id=str(owner or ""))
            validated_data[field_name] = file_url(request, stored)

    def create(self, validated_data):
        request = self.context.get("request")
        if request and hasattr(request, "user") and request.user.is_authenticated:
            validated_data["user_id"] = getattr(request.user, "sub", None) or str(
                request.user.id
            )
            validated_data["user_email"] = getattr(request.user, "email", "")
            validated_data["user_roles"] = getattr(request.user, "roles", [])
            validated_data["instructor_name"] = getattr(request.user, "name", "") or ""
        else:
            raise serializers.ValidationError(
                {"detail": "An authenticated user is required to create a course."}
            )

        self._handle_file_upload(validated_data, "thumbnail", "thumbnails")

        return super().create(validated_data)

    def update(self, instance, validated_data):
        self._handle_file_upload(validated_data, "thumbnail", "thumbnails")

        return super().update(instance, validated_data)


class CourseManageSerializer(serializers.ModelSerializer):
    """Ligne de la liste de gestion des cours (instructeur / administrateur)."""
    category_details = CategorySerializer(source="category", read_only=True)
    modules_count = serializers.SerializerMethodField()
    lessons_count = serializers.SerializerMethodField()
    publish_issues = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "subtitle",
            "status",
            "publish_issues",
            "level",
            "language",
            "price",
            "discount_price",
            "thumbnail",
            "category_details",
            "user_id",
            "user_email",
            "modules_count",
            "lessons_count",
            "total_students",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_modules_count(self, obj) -> int:
        return len(obj.modules.all())

    def get_lessons_count(self, obj) -> int:
        return sum(len(module.lessons.all()) for module in obj.modules.all())

    def get_publish_issues(self, obj: Course) -> list[str]:
        """
        This function lists what stops the course from being published, shown as a warning on the manage screen
        """
        return publishing.publish_issues(obj)


class CourseSearchSerializer(serializers.ModelSerializer):
    """Résultat de recherche : données publiques et légères d'un cours publié."""
    category_details = CategorySerializer(source="category", read_only=True)
    lessons_count = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "subtitle",
            "level",
            "language",
            "thumbnail",
            "instructor_name",
            "category_details",
            "average_rating",
            "total_students",
            "lessons_count",
        ]
        read_only_fields = fields

    def get_lessons_count(self, obj) -> int:
        return sum(
            len([lesson for lesson in module.lessons.all() if lesson.is_published])
            for module in obj.modules.all() if module.is_published
        )


class CourseStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Course.STATUS_CHOICES)
