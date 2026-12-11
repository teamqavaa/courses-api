from django.http import Http404, HttpResponse
from django.utils.http import content_disposition_header
from rest_framework.decorators import api_view, authentication_classes, permission_classes

from files.models import StoredFile


@api_view(['GET'])
@authentication_classes([])
@permission_classes([])
def serve_file(request, file_id):
    """
    GET /api/files/<uuid>/ : contenu d'un fichier stocké (identifiant non devinable, comme une URL d'hébergeur).
    Images affichées en ligne, documents téléchargés ; le contenu ne change jamais (cache long).
    """
    stored = StoredFile.objects.filter(pk=file_id).first()
    if stored is None:
        raise Http404('File not found.')
    response = HttpResponse(bytes(stored.data), content_type=stored.content_type)
    inline = stored.kind == 'image' or stored.content_type == 'application/pdf'
    response['Content-Disposition'] = content_disposition_header(not inline, stored.name)
    response['Content-Length'] = str(stored.size)
    response['Cache-Control'] = 'public, max-age=31536000, immutable'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"
    return response
