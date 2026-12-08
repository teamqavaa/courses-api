from rest_framework import serializers

from .models import Favorite


class FavoriteSerializer(serializers.ModelSerializer):
    course_id = serializers.UUIDField(source='course.id', read_only=True)
    course_slug = serializers.SlugField(source='course.slug', read_only=True)

    class Meta:
        model = Favorite
        fields = ['course_id', 'course_slug', 'created_at']


class FavoriteInputSerializer(serializers.Serializer):
    course_id = serializers.UUIDField()
