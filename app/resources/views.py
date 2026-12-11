# app/resources/views.py
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import permissions, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from core.permissions import CanManageCourses, can_edit_course, course_of, ensure_can_edit_course
from core.sso import OptionalSSOAuthentication
from resources.models import Resource
from resources.serializers import ResourceCreateUpdateSerializer, ResourceDetailSerializer


def _target(data):
    """Cours, module ou leçon auquel la ressource est rattachée (validated_data)."""
    return data.get('lesson') or data.get('module') or data.get('course')


class ResourceViewSet(viewsets.ModelViewSet):
    """
    Ressources (pièces jointes) d'un cours, d'un module ou d'une leçon.

    - GET /api/resources/?course= | ?module= | ?lesson=  : ressources publiées (toutes pour l'éditeur du cours)
    - POST/PATCH (multipart, champ `file`) : fichier vérifié et stocké en base, ou `external_url`
    - Écriture : administrateur, ou instructeur propriétaire du cours (comme modules et leçons)
    """

    authentication_classes = [OptionalSSOAuthentication]
    permission_classes = [CanManageCourses]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['course', 'module', 'lesson', 'resource_type', 'is_published']

    def get_queryset(self):
        queryset = Resource.objects.select_related('course', 'module__course', 'lesson__module__course')
        user = self.request.user
        if getattr(user, 'is_admin', False) or self.request.method not in permissions.SAFE_METHODS:
            return queryset
        if not getattr(user, 'is_instructor', False):
            return queryset.filter(is_published=True)
        visible = [r.pk for r in queryset if r.is_published or can_edit_course(user, course_of(_owner(r)))]
        return queryset.filter(pk__in=visible)

    def get_serializer_class(self):
        if self.action in ['list', 'retrieve']:
            return ResourceDetailSerializer
        return ResourceCreateUpdateSerializer

    def perform_create(self, serializer):
        ensure_can_edit_course(self.request.user, course_of(_target(serializer.validated_data)))
        serializer.save()

    def perform_update(self, serializer):
        target = _target(serializer.validated_data)
        if target is not None:
            ensure_can_edit_course(self.request.user, course_of(target))
        serializer.save()


def _owner(resource):
    return resource.lesson or resource.module or resource.course
