"""
Validation et enregistrement des fichiers envoyés (type réel vérifié sur le contenu, taille maximale).
Les messages d'erreur sont renvoyés tels quels à l'interface : en anglais.
"""
import io
import os

from django.db import transaction
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from files.models import StoredFile

MB = 1024 * 1024
IMAGE_MAX_BYTES = 2 * MB
DOCUMENT_MAX_BYTES = 10 * MB

# Formats d'image acceptés (pas de SVG : il peut contenir du script)
IMAGE_FORMATS = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp', 'GIF': 'image/gif'}

ZIP_MAGIC = b'PK\x03\x04'
DOCUMENT_TYPES = {
    '.pdf': ('application/pdf', b'%PDF'),
    '.docx': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document', ZIP_MAGIC),
    '.xlsx': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', ZIP_MAGIC),
    '.pptx': ('application/vnd.openxmlformats-officedocument.presentationml.presentation', ZIP_MAGIC),
    '.zip': ('application/zip', ZIP_MAGIC),
    '.txt': ('text/plain; charset=utf-8', None),
    '.md': ('text/markdown; charset=utf-8', None),
    '.csv': ('text/csv; charset=utf-8', None),
}
DOCUMENT_EXTENSIONS = ', '.join(ext.lstrip('.').upper() for ext in DOCUMENT_TYPES)


def _human(size):
    return f'{size // MB} MB'


def _read(upload, max_bytes, label):
    size = getattr(upload, 'size', None)
    if size is not None and size > max_bytes:
        raise serializers.ValidationError(f'{label} is too large: the maximum size is {_human(max_bytes)}.')
    data = upload.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise serializers.ValidationError(f'{label} is too large: the maximum size is {_human(max_bytes)}.')
    if not data:
        raise serializers.ValidationError(f'{label} is empty.')
    return data


def validate_image(upload):
    """Contenu et type MIME d'une image valide (JPEG, PNG, WebP, GIF, 2 MB max), sinon ValidationError."""
    data = _read(upload, IMAGE_MAX_BYTES, 'The image')
    try:
        with Image.open(io.BytesIO(data)) as image:
            image_format = image.format
            image.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise serializers.ValidationError('This file is not a valid image. Upload a JPG, PNG, WebP or GIF image.')
    if image_format not in IMAGE_FORMATS:
        raise serializers.ValidationError('Unsupported image type. Upload a JPG, PNG, WebP or GIF image.')
    return data, IMAGE_FORMATS[image_format]


def validate_document(upload):
    """Contenu et type MIME d'un document autorisé (10 MB max), sinon ValidationError."""
    extension = os.path.splitext(getattr(upload, 'name', '') or '')[1].lower()
    if extension not in DOCUMENT_TYPES:
        raise serializers.ValidationError(f'Unsupported file type. Allowed types: {DOCUMENT_EXTENSIONS}.')
    data = _read(upload, DOCUMENT_MAX_BYTES, 'The file')
    content_type, magic = DOCUMENT_TYPES[extension]
    if magic is not None and not data.startswith(magic):
        raise serializers.ValidationError(f'The file content does not match the {extension.lstrip(".").upper()} format.')
    if magic is None:
        try:
            data.decode('utf-8')
        except UnicodeDecodeError:
            raise serializers.ValidationError('Text files must be encoded in UTF-8.')
    return data, content_type


@transaction.atomic
def store_upload(upload, kind, owner_id=''):
    """Valide puis enregistre un fichier envoyé ; kind = 'image' ou 'document'."""
    data, content_type = validate_image(upload) if kind == 'image' else validate_document(upload)
    name = os.path.basename(getattr(upload, 'name', '') or 'file')[:255]
    return StoredFile.objects.create(
        name=name, content_type=content_type, size=len(data), data=data, kind=kind, owner_id=owner_id or '',
    )


def file_url(request, stored):
    """URL absolue publique du fichier (GET /api/files/<id>/)."""
    path = f'/api/files/{stored.id}/'
    return request.build_absolute_uri(path) if request is not None else path
