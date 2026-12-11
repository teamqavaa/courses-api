from django.urls import path

from files.views import serve_file

urlpatterns = [
    path('files/<uuid:file_id>/', serve_file, name='stored-file'),
]
