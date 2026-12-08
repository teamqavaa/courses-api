from django.contrib import admin

from .models import Favorite


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('user_id', 'course', 'created_at')
    search_fields = ('user_id', 'course__title', 'course__slug')
    list_select_related = ('course',)
