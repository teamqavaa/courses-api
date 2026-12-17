"""
Règles de publication : un cours n'est soumis, publié ou montré aux apprenants que si chacun de ses
modules visibles contient au moins une leçon visible
"""
from django.db.models import Exists, OuterRef, Q
from rest_framework import serializers

from courses.models import Course
from lessons.models import Lesson
from modules.models import Module

CHECKED_STATUSES = {'review', 'published'}
NEW_COURSE_MESSAGE = (
    'Save the course as a draft first, then add modules and lessons '
    'before sending it for review or publishing it.'
)
NO_MODULE_MESSAGE = 'Add at least one module with a lesson before publishing this course.'


def publish_issues(course: Course) -> list[str]:
    """
    This function lists what stops a course from being sent for review or published
    """
    visible_modules = sorted(
        (module for module in course.modules.all() if module.is_published),
        key=lambda module: module.order,
    )
    if not visible_modules:
        return [NO_MODULE_MESSAGE]
    empty_module_titles = [
        module.title
        for module in visible_modules
        if not any(lesson.is_published for lesson in module.lessons.all())
    ]
    if empty_module_titles:
        return [f'Add a lesson first to these modules: {", ".join(empty_module_titles)}.']
    return []


def ensure_new_course_status(new_status: str | None) -> None:
    """
    This function refuses a new course created for review or published, since it has no module yet
    """
    if new_status in CHECKED_STATUSES:
        raise serializers.ValidationError({'status': [NEW_COURSE_MESSAGE]})


def ensure_status_change_allowed(course: Course, new_status: str | None) -> None:
    """
    This function refuses a review or a publication while the course still has issues
    """
    if new_status not in CHECKED_STATUSES or new_status == course.status:
        return
    issues = publish_issues(course)
    if issues:
        raise serializers.ValidationError({'status': issues})


def learner_ready_filter() -> Q:
    """
    This function builds the filter of published courses whose visible modules all have a visible lesson
    """
    module_has_lesson = Lesson.objects.filter(module=OuterRef('pk'), is_published=True)
    visible_modules = Module.objects.filter(course=OuterRef('pk'), is_published=True)
    return (
        Q(status='published')
        & Q(Exists(visible_modules.filter(Exists(module_has_lesson))))
        & ~Q(Exists(visible_modules.exclude(Exists(module_has_lesson))))
    )


def is_learner_ready(course: Course) -> bool:
    """
    This function tells whether a course can be shown to learners
    """
    return Course.objects.filter(learner_ready_filter(), pk=course.pk).exists()


def ensure_module_can_be_shown(module: Module) -> None:
    """
    This function refuses to make an empty module visible in a published course
    """
    if module.course.status == 'published' and not module.lessons.filter(is_published=True).exists():
        raise serializers.ValidationError(
            {'is_published': [f'Add a lesson first to "{module.title}", then make it visible.']}
        )


def ensure_lesson_can_be_removed(lesson: Lesson) -> None:
    """
    This function refuses to hide, move or delete the last visible lesson of a visible module in a published course
    """
    module = lesson.module
    if module.course.status != 'published' or not module.is_published or not lesson.is_published:
        return
    if not module.lessons.filter(is_published=True).exclude(pk=lesson.pk).exists():
        raise serializers.ValidationError(
            {'detail': f'"{lesson.title}" is the last lesson of "{module.title}": '
                       'add a lesson first, or hide the module.'}
        )


def ensure_module_can_be_removed(module: Module) -> None:
    """
    This function refuses to hide or delete the last visible module with lessons of a published course
    """
    course = module.course
    if course.status != 'published' or not module.is_published:
        return
    other_modules = course.modules.filter(is_published=True, lessons__is_published=True).exclude(pk=module.pk)
    if not other_modules.exists():
        raise serializers.ValidationError(
            {'detail': f'"{module.title}" is the only module with lessons of this published course: '
                       'add another module with a lesson first, or move the course back to draft.'}
        )
