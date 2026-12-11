from django.contrib import admin

from files.models import StoredFile


@admin.register(StoredFile)
class StoredFileAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'content_type', 'size', 'owner_id', 'created_at')
    list_filter = ('kind',)
    search_fields = ('name', 'owner_id')
    exclude = ('data',)
    readonly_fields = ('name', 'kind', 'content_type', 'size', 'owner_id', 'created_at')
