"""
Règles des labs (lot 4) : lab sans étape (libre pratique), lab d'un cours réservé à ses inscrits,
titres en double refusés.
"""
from unittest.mock import patch

from rest_framework.test import APITestCase

from categories.models import Category
from core.tests import USER_ID, FakeSigningKey, make_token
from courses.models import Course
from enrollments.models import Enrollment
from lab.models import Lab
from lessons.models import Lesson
from modules.models import Module

ADMIN = {'sub': 'admin-1', 'roles': ['admin']}
INSTRUCTOR = {'sub': 'instructor-1', 'roles': ['instructor']}


@patch('core.sso._jwks_client.get_signing_key_from_jwt', return_value=FakeSigningKey())
class LabAccessRulesTests(APITestCase):

    def setUp(self):
        category = Category.objects.create(name='Data')
        self.course = Course.objects.create(
            category=category, title='Python Basics', description='d', price='10.00',
            user_id='instructor-1', status='published',
        )
        module = Module.objects.create(course=self.course, title='Module 1', order=1)
        self.guided = Lab.objects.create(title='Guided lists', status=Lab.Status.PUBLISHED)
        Lesson.objects.create(module=module, title='Lab', order=1, lesson_type='LAB', lab=self.guided)
        self.free = Lab.objects.create(title='Playground', status=Lab.Status.PUBLISHED)

    def auth(self, **claims):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {make_token(**claims)}')

    def slugs(self):
        return {lab['slug'] for lab in self.client.get('/api/labs/').json()}

    # Lab d'un cours
    def test_course_lab_hidden_from_visitors_and_non_enrolled(self, _):
        self.assertEqual(self.slugs(), {self.free.slug})
        self.auth()
        self.assertEqual(self.slugs(), {self.free.slug})

    def test_course_lab_detail_requires_enrollment(self, _):
        self.auth()
        response = self.client.get(f'/api/labs/{self.guided.slug}/')
        self.assertEqual(response.status_code, 403)
        data = response.json()
        self.assertEqual(data['code'], 'enrollment_required')
        self.assertEqual(data['course'], self.course.slug)
        self.assertIn('enrol in the course', data['detail'])
        # Sessions et exécution passent par la même règle
        self.assertEqual(self.client.get(f'/api/sessions/{self.guided.id}/').status_code, 403)

    def test_enrolled_learner_opens_course_lab(self, _):
        Enrollment.objects.create(user_id=USER_ID, course=self.course)
        self.auth()
        self.assertEqual(self.slugs(), {self.free.slug, self.guided.slug})
        self.assertEqual(self.client.get(f'/api/labs/{self.guided.slug}/').status_code, 200)
        self.assertEqual(self.client.get(f'/api/sessions/{self.guided.id}/').status_code, 200)

    def test_admin_and_instructors_keep_access(self, _):
        self.auth(**ADMIN)
        self.assertEqual(self.client.get(f'/api/labs/{self.guided.slug}/').status_code, 200)
        self.auth(**INSTRUCTOR)
        self.assertEqual(self.client.get(f'/api/labs/{self.guided.slug}/').status_code, 200)

    def test_draft_lab_stays_not_found(self, _):
        draft = Lab.objects.create(title='Draft lab')
        self.auth()
        self.assertEqual(self.client.get(f'/api/labs/{draft.slug}/').status_code, 404)

    # Lab sans étape
    def test_lab_without_steps_can_be_created_and_opened(self, _):
        self.auth(**ADMIN)
        response = self.client.post('/api/labs/', {
            'title': 'SQL sandbox', 'language': 'python', 'status': 'published', 'starter_code': 'print(1)',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['objectives'], [])
        self.auth()
        self.assertEqual(self.client.get(f"/api/labs/{response.json()['slug']}/").status_code, 200)

    # Titres en double
    def test_duplicate_title_is_refused(self, _):
        self.auth(**ADMIN)
        response = self.client.post('/api/labs/', {'title': '  playground '}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['title'], ['A lab with this title already exists. Choose another title.'])
        renamed = self.client.patch(f'/api/labs/{self.free.slug}/', {'title': 'Guided Lists'}, format='json')
        self.assertEqual(renamed.status_code, 400)

    def test_same_lab_keeps_its_title(self, _):
        self.auth(**ADMIN)
        response = self.client.patch(f'/api/labs/{self.free.slug}/', {'title': 'Playground', 'description': 'x'},
                                     format='json')
        self.assertEqual(response.status_code, 200, response.content)
