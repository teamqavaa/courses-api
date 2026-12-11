from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.video_urls import parse_video_url, validate_video_url
from .models import Video


class VideoSerializer(serializers.ModelSerializer):
    """
    Serializer complet pour la gestion CRUD des vidéos (Instructeur / Admin).
    """
    duration_in_minutes = serializers.SerializerMethodField(
        read_only=True,
        help_text="Duration in minutes"
    )

    class Meta:
        model = Video
        fields = [  # noqa: RUF012
            'id',
            'lesson',
            'title',
            'provider',
            'video_url',
            'external_id',
            'thumbnail_url',
            'duration_in_minutes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']  # noqa: RUF012

    @extend_schema_field(serializers.IntegerField())
    def get_duration_in_minutes(self, obj) -> int:
        return round(obj.duration_in_seconds / 60) if getattr(obj, 'duration_in_seconds', None) else 0

    def validate_video_url(self, value):
        # Vidéos hébergées sur YouTube ou Vimeo uniquement (lien vérifié : domaine et identifiant)
        return validate_video_url(value)

    def validate(self, attrs):
        # Fournisseur et identifiant déduits du lien : jamais incohérents avec l'URL
        if 'video_url' in attrs:
            provider, external_id = parse_video_url(attrs['video_url'])
            attrs['provider'] = provider
            attrs['external_id'] = external_id
        return attrs


class VideoReadPublicSerializer(serializers.ModelSerializer):
    """
    Serializer restreint pour la consultation par l'élève (GET dans LessonDetailSerializer).
    """
    duration_in_minutes = serializers.SerializerMethodField(
        read_only=True,
        help_text="Duration in minutes"
    )

    class Meta:
        model = Video
        ref_name = 'VideoReadPublic'  # Enregistrement explicite pour Swagger
        fields = [  # noqa: RUF012
            'id',
            # 'lesson' A ÉTÉ RETIRÉ : la leçon contient déjà la vidéo, pas besoin de circularité !
            'title',
            'provider',
            'video_url',
            'thumbnail_url',
            'duration_in_minutes',
        ]
        read_only_fields = fields

    @extend_schema_field(serializers.IntegerField())
    def get_duration_in_minutes(self, obj) -> int:
        return round(obj.duration_in_seconds / 60) if getattr(obj, 'duration_in_seconds', None) else 0
