# app/resources/serializers.py
from rest_framework import serializers
from files.services import file_url, store_upload, validate_document, validate_image
from resources.models import Resource


class ResourceDetailSerializer(serializers.ModelSerializer):
    """Serializer pour la LECTURE (GET)."""
    file_size_formatted = serializers.SerializerMethodField()

    class Meta:
        model = Resource
        fields = [
            'id',
            'course',
            'module',
            'lesson',
            'title',
            'description',
            'resource_type',
            'file',
            'external_url',
            'file_size_bytes',
            'file_size_formatted',
            'is_preview_allowed',
            'is_published',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_file_size_formatted(self, obj) -> str:
        """Retourne la taille en Mo ou Ko."""
        bytes_count = obj.file_size_bytes
        if not bytes_count:
            return "0 KB"
        if bytes_count >= 1024 * 1024:
            return f"{round(bytes_count / (1024 * 1024), 2)} MB"
        return f"{round(bytes_count / 1024, 2)} KB"


class ResourceCreateUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer pour la CRÉATION / MODIFICATION (POST, PUT, PATCH).
    Un fichier envoyé (`file`) est vérifié (type réel, taille) puis stocké en base : la ressource pointe alors
    vers son URL publique (`external_url`), le disque de Cloud Run étant éphémère.
    """
    title = serializers.CharField(max_length=120)
    description = serializers.CharField(max_length=500, required=False, allow_blank=True)
    file = serializers.FileField(required=False, allow_null=True, write_only=True)

    class Meta:
        model = Resource
        fields = [
            'id',
            'course',
            'module',
            'lesson',
            'title',
            'description',
            'resource_type',
            'file',
            'external_url',
            'is_preview_allowed',
            'is_published',
        ]
        read_only_fields = ['id']

    def validate(self, attrs):
        course = attrs.get('course') or getattr(self.instance, 'course', None)
        module = attrs.get('module') or getattr(self.instance, 'module', None)
        lesson = attrs.get('lesson') or getattr(self.instance, 'lesson', None)
        file = attrs.get('file') or getattr(self.instance, 'file', None)
        external_url = attrs.get('external_url') or getattr(self.instance, 'external_url', None)

        if not any([course, module, lesson]):
            raise serializers.ValidationError("Attach the resource to a course, a module or a lesson.")

        if not file and not external_url:
            raise serializers.ValidationError("Provide a file or an external link.")

        return attrs

    def validate_file(self, value):
        # Vérifié ici (type réel, taille) pour que l'erreur s'affiche sous le champ fichier
        if value:
            is_image = self.initial_data.get('resource_type') == Resource.ResourceTypeChoices.IMAGE
            (validate_image if is_image else validate_document)(value)
            value.seek(0)
        return value

    def _store_file(self, validated_data):
        upload = validated_data.pop('file', None)
        if not upload:
            return
        request = self.context.get('request')
        is_image = validated_data.get('resource_type') == Resource.ResourceTypeChoices.IMAGE
        stored = store_upload(upload, 'image' if is_image else 'document', owner_id=str(getattr(request.user, 'id', '')))
        validated_data['external_url'] = file_url(request, stored)
        validated_data['file_size_bytes'] = stored.size
        if not validated_data.get('resource_type'):
            validated_data['resource_type'] = (
                Resource.ResourceTypeChoices.ARCHIVE if stored.content_type == 'application/zip'
                else Resource.ResourceTypeChoices.DOCUMENT
            )

    def create(self, validated_data):
        self._store_file(validated_data)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        self._store_file(validated_data)
        return super().update(instance, validated_data)
