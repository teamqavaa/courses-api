from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from core.ordering import ReorderSerializer, apply_order
from core.permissions import CanManageCourses, course_of, ensure_can_edit_course
from courses.publishing import ensure_module_can_be_removed, ensure_module_can_be_shown
from lessons.models import Lesson

from modules.models import Module
from modules.serializers import ModuleDetailSerializer, ModuleCreateUpdateSerializer  # 👈 Nom corrigé ici


class ModuleViewSet(viewsets.ModelViewSet):
    """
    ViewSet pour la gestion des Modules via Authentification SSO.

    - GET  /api/modules/             : Liste des modules (filtrable par course)
    - GET  /api/modules/{uuid}/      : Récupère uniquement les infos du module
    - POST /api/modules/             : Crée un module (Réservé rôle Instructor / Admin SSO)
    - PUT/PATCH /api/modules/{uuid}/ : Modifie un module (Réservé rôle Instructor / Admin SSO)
    - DELETE /api/modules/{uuid}/    : Supprime un module (Réservé rôle Instructor / Admin SSO)
    """
    permission_classes = [permissions.IsAuthenticated, CanManageCourses]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['course', 'is_published', 'is_free']

    def get_queryset(self):
        """
        Filtrage des modules selon le rôle SSO :
        - Instructeurs / Admins : Voient tous les modules (publiés ou brouillons).
        - Autres rôles (ex: Étudiants) : Voient uniquement les modules publiés.
        """
        user = self.request.user
        queryset = Module.objects.select_related('course').all()

        if getattr(user, 'is_instructor', False):
            return queryset

        return queryset.filter(is_published=True)

    def perform_create(self, serializer):
        # Un instructeur n'ajoute du contenu qu'à ses propres cours
        course = course_of(serializer.validated_data.get('course'))
        ensure_can_edit_course(self.request.user, course)
        # Cours publié : un nouveau module reste masqué tant qu'il n'a pas de leçon
        if course.status == 'published':
            serializer.save(is_published=False)
            return
        serializer.save()

    def perform_update(self, serializer):
        if serializer.validated_data.get('course'):
            ensure_can_edit_course(self.request.user, course_of(serializer.validated_data.get('course')))
        module = serializer.instance
        visible = serializer.validated_data.get('is_published')
        if visible is True and not module.is_published:
            ensure_module_can_be_shown(module)
        if visible is False and module.is_published:
            ensure_module_can_be_removed(module)
        serializer.save()

    def perform_destroy(self, instance):
        # Cours publié : son dernier module avec des leçons ne peut pas disparaître
        ensure_module_can_be_removed(instance)
        instance.delete()

    def get_serializer_class(self):
        """
        - GET : Retourne uniquement les infos du module via ModuleDetailSerializer.
        - POST/PUT/PATCH : Utilise ModuleCreateUpdateSerializer.
        """
        if self.action in ['list', 'retrieve', 'by_course']:
            return ModuleDetailSerializer
        return ModuleCreateUpdateSerializer  # 👈 Nom corrigé ici

    @action(detail=True, methods=['post'], url_path='reorder-lessons')
    def reorder_lessons(self, request, pk=None):
        """
        POST /api/modules/<uuid>/reorder-lessons/ {"ids": [<lesson uuid>, ...]}
        Nouvel ordre de toutes les leçons du module (propriétaire du cours ou administrateur).
        """
        module = self.get_object()
        serializer = ReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        apply_order(Lesson.objects.filter(module=module), serializer.validated_data['ids'])
        lessons = Lesson.objects.filter(module=module).order_by('order').values('id', 'order')
        return Response({'detail': 'Lesson order saved.', 'lessons': list(lessons)})

    @action(detail=False, methods=['get'], url_path='by-course/(?P<course_id>[^/.]+)')
    def by_course(self, request, course_id=None):
        """
        Endpoint utilitaire pour récupérer les modules d'un cours spécifique.
        - GET /api/modules/by-course/{course_uuid}/
        """
        modules = self.get_queryset().filter(course_id=course_id).order_by('order')
        serializer = ModuleDetailSerializer(modules, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)
