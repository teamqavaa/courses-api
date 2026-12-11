from django.core.exceptions import ValidationError
from django.db.models import Exists, OuterRef, Q
from django.http import Http404
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

from lab.models import Lab
from lessons.models import Lesson

ENROLLMENT_REQUIRED = 'This lab is part of a course: enrol in the course to open it.'


def get_user_id(request):
    user_id = str(getattr(request.user, 'id', '') or '').strip()
    if not user_id:
        raise AuthenticationFailed('The SSO token has no sub claim.')
    return user_id


def _course_access_filter(user):
    """
    Lab rattaché à une leçon de cours (lab guidé) : réservé aux inscrits d'un de ces cours.
    Lab sans leçon (libre pratique, modèle) : ouvert à tous.
    """
    linked = Lesson.objects.filter(lab=OuterRef('pk'))
    allowed = ~Exists(linked)
    user_id = str(getattr(user, 'id', '') or '') if getattr(user, 'is_authenticated', False) else ''
    if user_id:
        allowed |= Exists(linked.filter(module__course__enrollments__user_id=user_id))
    return allowed


def visible_labs(user=None):
    """
    Labs visibles par l'utilisateur : un admin (rôle admin/superadmin/superuser, is_staff ou
    is_superuser) voit tout, un instructeur les labs publiés et les siens ; les autres les labs
    publiés, et parmi eux ceux d'un cours seulement s'ils y sont inscrits.
    """
    queryset = Lab.objects.prefetch_related('objectives', 'skills')
    if getattr(user, 'is_admin', False):
        return queryset
    if getattr(user, 'is_instructor', False) and getattr(user, 'id', None):
        return queryset.filter(Q(status=Lab.Status.PUBLISHED) | Q(user_id=str(user.id)))
    return queryset.filter(_course_access_filter(user), status=Lab.Status.PUBLISHED)


def _find(queryset, reference):
    try:
        return queryset.get(slug=reference)
    except Lab.DoesNotExist:
        pass
    try:
        return queryset.get(pk=reference)
    except (Lab.DoesNotExist, ValidationError, ValueError):
        return None


def get_lab(lab_ref, user=None):
    """
    Lab par slug (ou ancien UUID), parmi ceux que l'utilisateur peut voir ; 404 sinon.
    Lab publié d'un cours où l'utilisateur n'est pas inscrit : 403 avec le cours à rejoindre.
    """
    reference = str(lab_ref)
    lab = _find(visible_labs(user), reference)
    if lab is not None:
        return lab

    restricted = _find(Lab.objects.filter(status=Lab.Status.PUBLISHED), reference)
    if restricted is not None:
        lesson = (
            Lesson.objects.filter(lab=restricted, module__course__status='published')
            .select_related('module__course').order_by('module__course__title').first()
        )
        detail = {'detail': ENROLLMENT_REQUIRED, 'code': 'enrollment_required'}
        if lesson is not None:
            detail['course'] = lesson.module.course.slug
            detail['course_title'] = lesson.module.course.title
        raise PermissionDenied(detail)
    raise Http404('Lab not found.')
