"""
Liens vidéo acceptés : YouTube et Vimeo (les vidéos ne sont pas hébergées par Ignite).
parse_video_url renvoie (fournisseur, identifiant) ou None si le lien n'est pas une vidéo reconnue.
"""
import re
from urllib.parse import parse_qs, urlparse

from rest_framework import serializers

YOUTUBE_ID = re.compile(r'^[A-Za-z0-9_-]{11}$')
YOUTUBE_HOSTS = {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtube-nocookie.com',
                 'www.youtube-nocookie.com'}
VIMEO_HOSTS = {'vimeo.com', 'www.vimeo.com', 'player.vimeo.com'}

INVALID_VIDEO_URL = (
    'Enter a valid YouTube or Vimeo video link, for example https://www.youtube.com/watch?v=… '
    'or https://vimeo.com/123456789.'
)


def parse_video_url(url):
    if not url or not isinstance(url, str):
        return None
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return None
    if parsed.scheme not in ('http', 'https'):
        return None
    host = (parsed.hostname or '').lower()
    parts = [part for part in parsed.path.split('/') if part]

    if host == 'youtu.be':
        candidate = parts[0] if parts else ''
    elif host in YOUTUBE_HOSTS:
        if parts[:1] == ['watch']:
            candidate = parse_qs(parsed.query).get('v', [''])[0]
        elif len(parts) >= 2 and parts[0] in ('embed', 'shorts', 'live', 'v'):
            candidate = parts[1]
        else:
            candidate = ''
    elif host in VIMEO_HOSTS:
        numeric = [part for part in parts if part.isdigit()]
        return ('VIMEO', numeric[0]) if numeric else None
    else:
        return None
    return ('YOUTUBE', candidate) if YOUTUBE_ID.match(candidate or '') else None


def validate_video_url(url):
    """Lien normalisé (espaces retirés) d'une vidéo YouTube ou Vimeo, sinon ValidationError."""
    if parse_video_url(url) is None:
        raise serializers.ValidationError(INVALID_VIDEO_URL)
    return url.strip()
