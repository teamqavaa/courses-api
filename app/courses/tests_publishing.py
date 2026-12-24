"""
Règles de publication : un cours sans module, ou avec un module visible sans leçon visible, n'est ni soumis,
ni publié, ni montré aux apprenants ; un cours publié ne peut pas perdre sa dernière leçon
"""
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from categories.models import Category
from core.tests import FakeSigningKey
from favorites.models import Favorite
from lessons.models import Lesson
from modules.models import Module
from .models import Course
from .publishing import NEW_COURSE_MESSAGE, NO_MODULE_MESSAGE
from .tests import ADMIN_ID, INSTRUCTOR_ID, STUDENT_ID, auth_client


@patch('core.sso._jwks_client.get_signing_key_from_jwt', return_value=FakeSigningKey())
class CoursePublishingTests(TestCase):
    """Tests of the publishing rules"""

    def setUp(self):
        self.category = Category.objects.create(name='Dev', slug='dev')
        self.instructor = auth_client(INSTRUCTOR_ID, ['instructor'])
        self.admin = auth_client(ADMIN_ID, ['student'], is_staff=True)
        self.student = auth_client(STUDENT_ID, ['student'])

    def create_course(self, title: str, status: str = 'draft') -> Course:
        """
        This function creates a course owned by the instructor
        """
        return Course.objects.create(
            category=self.category, title=title, description='desc', price='20.00',
            user_id=INSTRUCTOR_ID, user_email='i@qavaa.com', status=status,
        )

    def create_module(self, course: Course, title: str, order: int, is_published: bool = True) -> Module:
        """
        This function adds a module to a course
        """
        return Module.objects.create(course=course, title=title, order=order, is_published=is_published)

    def create_lesson(self, module: Module, title: str, order: int, is_published: bool = True) -> Lesson:
        """
        This function adds a lesson to a module
        """
        return Lesson.objects.create(module=module, title=title, order=order, is_published=is_published)

    def publish(self, course: Course, client: APIClient | None = None, status: str = 'published'):
        """
        This function asks the status route to move a course to a new status
        """
        return (client or self.admin).post(f'/api/courses/{course.slug}/status/', {'status': status}, format='json')

    def payload(self, **extra) -> dict:
        """
        This function builds the body of a new course
        """
        return {'title': 'New course', 'description': 'Description', 'price': '15.00',
                'category': str(self.category.id), 'level': 'beginner', **extra}

    # --- Création ---

    def test_new_course_cannot_be_created_published_or_for_review(self, signing_key):
        res = self.admin.post('/api/courses/', self.payload(status='published'), format='json')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['status'], [NEW_COURSE_MESSAGE])
        res = self.instructor.post('/api/courses/', self.payload(status='review'), format='json')
        self.assertEqual(res.status_code, 400)
        self.assertFalse(Course.objects.exists())

    def test_new_course_is_created_as_draft(self, signing_key):
        res = self.instructor.post('/api/courses/', self.payload(status='draft'), format='json')
        self.assertEqual(res.status_code, 201, res.data)

    # --- Publication et soumission ---

    def test_course_without_module_cannot_be_published(self, signing_key):
        course = self.create_course('Empty')
        res = self.publish(course)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['status'], [NO_MODULE_MESSAGE])
        course.refresh_from_db()
        self.assertEqual(course.status, 'draft')

    def test_hidden_modules_do_not_count(self, signing_key):
        course = self.create_course('Hidden only')
        module = self.create_module(course, 'Hidden', 1, is_published=False)
        self.create_lesson(module, 'Lesson', 1)
        self.assertEqual(self.publish(course).data['status'], [NO_MODULE_MESSAGE])

    def test_module_without_lesson_is_named_in_the_message(self, signing_key):
        course = self.create_course('Half done')
        ready = self.create_module(course, 'Basics', 1)
        self.create_lesson(ready, 'Variables', 1)
        self.create_module(course, 'Data structures', 2)
        hidden_lesson_module = self.create_module(course, 'Algorithms', 3)
        self.create_lesson(hidden_lesson_module, 'Sorting', 1, is_published=False)
        res = self.publish(course)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['status'], ['Add a lesson first to these modules: Data structures, Algorithms.'])

    def test_complete_course_is_published(self, signing_key):
        course = self.create_course('Complete')
        self.create_lesson(self.create_module(course, 'Basics', 1), 'Variables', 1)
        res = self.publish(course)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['publish_issues'], [])

    def test_broken_course_cannot_be_sent_for_review(self, signing_key):
        course = self.create_course('Empty')
        res = self.publish(course, self.instructor, status='review')
        self.assertEqual(res.status_code, 400)
        res = self.instructor.patch(f'/api/courses/{course.slug}/', {'status': 'review'}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['status'], [NO_MODULE_MESSAGE])

    def test_broken_course_cannot_be_published_from_the_course_form(self, signing_key):
        course = self.create_course('Empty')
        res = self.admin.patch(f'/api/courses/{course.slug}/', {'status': 'published'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_saving_an_already_published_course_is_not_checked_again(self, signing_key):
        course = self.create_course('Old broken', status='published')
        res = self.admin.patch(f'/api/courses/{course.slug}/', {'title': 'Renamed', 'status': 'published'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_broken_course_can_go_back_to_draft(self, signing_key):
        course = self.create_course('Old broken', status='published')
        self.assertEqual(self.publish(course, status='draft').status_code, 200)

    # --- Côté apprenant ---

    def test_broken_published_course_is_hidden_from_learners(self, signing_key):
        broken = self.create_course('Broken', status='published')
        self.create_module(broken, 'Empty module', 1)
        ready = self.create_course('Ready', status='published')
        self.create_lesson(self.create_module(ready, 'Basics', 1), 'Variables', 1)

        self.assertEqual([course['slug'] for course in APIClient().get('/api/courses/').data], [ready.slug])
        self.assertEqual(self.student.get(f'/api/courses/{broken.slug}/').status_code, 404)
        search = APIClient().get('/api/courses/search/', {'q': 'broken'})
        self.assertEqual(search.data['results'], [])
        self.assertEqual(self.student.post('/api/favorites/', {'course_id': str(broken.id)}, format='json').status_code,
                         404)
        Favorite.objects.create(user_id=STUDENT_ID, course=broken)
        self.assertEqual(self.student.get('/api/favorites/').data, [])

    def test_broken_published_course_stays_visible_to_admin_and_owner(self, signing_key):
        broken = self.create_course('Broken', status='published')
        self.assertEqual(self.admin.get(f'/api/courses/{broken.slug}/').status_code, 200)
        self.assertEqual(self.instructor.get(f'/api/courses/{broken.slug}/').status_code, 200)

    def test_manage_list_warns_about_broken_courses(self, signing_key):
        broken = self.create_course('Broken', status='published')
        self.create_module(broken, 'Empty module', 1)
        row = self.admin.get('/api/courses/manage/').data[0]
        self.assertEqual(row['publish_issues'], ['Add a lesson first to these modules: Empty module.'])

    # --- Cours publié : contenu protégé ---

    def published_course(self) -> tuple[Course, Module, Lesson]:
        """
        This function builds a published course with one module and one lesson
        """
        course = self.create_course('Live', status='published')
        module = self.create_module(course, 'Basics', 1)
        lesson = self.create_lesson(module, 'Variables', 1)
        return course, module, lesson

    def test_new_module_of_published_course_is_saved_hidden(self, signing_key):
        course, module, lesson = self.published_course()
        res = self.admin.post('/api/modules/', {'course': str(course.id), 'title': 'Next', 'order': 2}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertFalse(Module.objects.get(pk=res.data['id']).is_published)

    def test_empty_module_cannot_be_shown_in_published_course(self, signing_key):
        course, module, lesson = self.published_course()
        empty = self.create_module(course, 'Next', 2, is_published=False)
        res = self.admin.patch(f'/api/modules/{empty.id}/', {'is_published': True}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['is_published'], ['Add a lesson first to "Next", then make it visible.'])
        self.create_lesson(empty, 'Lists', 1)
        res = self.admin.patch(f'/api/modules/{empty.id}/', {'is_published': True}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_last_lesson_of_visible_module_cannot_be_removed(self, signing_key):
        course, module, lesson = self.published_course()
        message = '"Variables" is the last lesson of "Basics": add a lesson first, or hide the module.'
        res = self.admin.delete(f'/api/lessons/{lesson.id}/')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(str(res.data['detail']), message)
        res = self.admin.patch(f'/api/lessons/{lesson.id}/', {'is_published': False}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertTrue(Lesson.objects.filter(pk=lesson.pk, is_published=True).exists())

    def test_last_lesson_cannot_be_moved_to_another_module(self, signing_key):
        course, module, lesson = self.published_course()
        other = self.create_module(course, 'Other', 2, is_published=False)
        res = self.admin.patch(f'/api/lessons/{lesson.id}/', {'module': str(other.id)}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_lesson_can_be_removed_when_another_remains(self, signing_key):
        course, module, lesson = self.published_course()
        self.create_lesson(module, 'Loops', 2)
        self.assertEqual(self.admin.delete(f'/api/lessons/{lesson.id}/').status_code, 204)

    def test_last_module_with_lessons_cannot_be_removed(self, signing_key):
        course, module, lesson = self.published_course()
        self.assertEqual(self.admin.delete(f'/api/modules/{module.id}/').status_code, 400)
        res = self.admin.patch(f'/api/modules/{module.id}/', {'is_published': False}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertTrue(Module.objects.filter(pk=module.pk, is_published=True).exists())

    def test_draft_course_content_can_change_freely(self, signing_key):
        course = self.create_course('Draft')
        module = self.create_module(course, 'Basics', 1)
        lesson = self.create_lesson(module, 'Variables', 1)
        self.assertEqual(self.admin.delete(f'/api/lessons/{lesson.id}/').status_code, 204)
        self.assertEqual(self.admin.delete(f'/api/modules/{module.id}/').status_code, 204)
