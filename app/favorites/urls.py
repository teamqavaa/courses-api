# app/favorites/urls.py
from django.urls import path

from .views import FavoriteDetailView, FavoriteListView

urlpatterns = [
    path('favorites/', FavoriteListView.as_view(), name='favorite-list'),
    path('favorites/<uuid:course_id>/', FavoriteDetailView.as_view(), name='favorite-detail'),
]
