from django.utils.text import slugify

from courses.models import Course

# Segments d'URL de /api/courses/ qui ne peuvent pas servir de slug (ex. /api/courses/manage/)
RESERVED_SLUGS = {'manage', 'search', 'my-enrollments'}


def generate_slug(text: str) -> str:
    """
    This function creates a free slug for a new course: python, python-2, python-3
    """
    base = slugify(text)[:240] or 'course'  # place pour le suffixe (max_length=255)
    slug, number = base, 2
    while slug in RESERVED_SLUGS or Course.objects.filter(slug=slug).exists():
        slug, number = f'{base}-{number}', number + 1
    return slug
