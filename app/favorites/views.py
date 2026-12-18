from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.sso import SSOAuthentication
from courses.models import Course
from courses.publishing import learner_ready_filter
from .models import Favorite
from .serializers import FavoriteInputSerializer, FavoriteSerializer


class FavoriteListView(APIView):
    """
    Favoris de l'utilisateur connecté (sub du token SSO).

    - GET  /api/favorites/                : cours en favori (les plus récents d'abord)
    - POST /api/favorites/ {course_id}    : ajoute un cours publié (idempotent : 200 s'il y est déjà)
    """
    authentication_classes = [SSOAuthentication]
    permission_classes = [IsAuthenticated]

    def queryset(self, request):
        return Favorite.objects.filter(user_id=str(request.user.id)).select_related('course')

    @extend_schema(responses=FavoriteSerializer(many=True))
    def get(self, request):
        favorites = self.queryset(request).filter(course__in=Course.objects.filter(learner_ready_filter()))
        return Response(FavoriteSerializer(favorites, many=True).data)

    @extend_schema(request=FavoriteInputSerializer, responses=FavoriteSerializer)
    def post(self, request):
        data = FavoriteInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        course = Course.objects.filter(learner_ready_filter(), id=data.validated_data['course_id']).first()
        if course is None:
            return Response({'detail': 'Course not found.'}, status=status.HTTP_404_NOT_FOUND)
        favorite, created = Favorite.objects.get_or_create(user_id=str(request.user.id), course=course)
        return Response(
            FavoriteSerializer(favorite).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class FavoriteDetailView(APIView):
    """DELETE /api/favorites/<course_id>/ : retire le cours des favoris (204, même s'il n'y était pas)."""
    authentication_classes = [SSOAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, course_id):
        Favorite.objects.filter(user_id=str(request.user.id), course_id=course_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
