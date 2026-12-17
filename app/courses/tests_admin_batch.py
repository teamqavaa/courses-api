"""
Gestion des cours par les instructeurs / admins : fichiers stockés en base (miniatures, pièces jointes),
validation des liens vidéo, contenu obligatoire, longueurs maximales, ordre des leçons et modules,
brouillons masqués aux apprenants, inscription gratuite.
"""
import io
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image
from rest_framework.test import APIClient

from categories.models import Category
from core.tests import FakeSigningKey
from core.video_urls import parse_video_url
from enrollments.models import Enrollment
from files.models import StoredFile
from lessons.models import Lesson
from modules.models import Module
from resources.models import Resource

from .models import Course
from .tests import ADMIN_ID, INSTRUCTOR_ID, OTHER_INSTRUCTOR_ID, STUDENT_ID, add_published_lesson, auth_client


def png_bytes(size=(4, 4)):
    buffer = io.BytesIO()
    Image.new('RGB', size, 'red').save(buffer, format='PNG')
    return buffer.getvalue()


class VideoUrlParsingTests(TestCase):

    def test_youtube_and_vimeo_links_are_recognised(self):
        self.assertEqual(parse_video_url('https://www.youtube.com/watch?v=D1B_BkGHbqs'), ('YOUTUBE', 'D1B_BkGHbqs'))
        self.assertEqual(parse_video_url('https://youtu.be/xkZMUX_oQX4?si=abc'), ('YOUTUBE', 'xkZMUX_oQX4'))
        self.assertEqual(parse_video_url('https://www.youtube.com/embed/D1B_BkGHbqs'), ('YOUTUBE', 'D1B_BkGHbqs'))
        self.assertEqual(parse_video_url('https://vimeo.com/123456789'), ('VIMEO', '123456789'))
        self.assertEqual(parse_video_url('https://player.vimeo.com/video/123456789'), ('VIMEO', '123456789'))

    def test_invalid_links_are_rejected(self):
        for url in ['https://www.youtube.com/watch?v=short', 'https://example.com/video.mp4',
                    'https://vimeo.com/channels/staff', 'javascript:alert(1)', 'not a url', '']:
            self.assertIsNone(parse_video_url(url), url)


@patch('core.sso._jwks_client.get_signing_key_from_jwt', return_value=FakeSigningKey())
class CourseAdminBatchTests(TestCase):

    def setUp(self):
        self.category = Category.objects.create(name='Dev', slug='dev')
        self.instructor = auth_client(INSTRUCTOR_ID, ['instructor'])
        self.other = auth_client(OTHER_INSTRUCTOR_ID, ['instructor'])
        self.admin = auth_client(ADMIN_ID, ['student'], is_staff=True)
        self.student = auth_client(STUDENT_ID, ['student'])
        self.course = Course.objects.create(
            category=self.category, title='Python', description='desc', price='20.00',
            user_id=INSTRUCTOR_ID, user_email='i@qavaa.com', status='published',
        )
        self.module = Module.objects.create(course=self.course, title='M1', order=1, is_published=True)

    def _payload(self, **extra):
        return {'title': 'New course', 'description': 'Description', 'price': '15.00',
                'category': str(self.category.id), 'level': 'beginner', **extra}

    # --- Miniature ---

    def test_thumbnail_upload_is_stored_in_database_and_served(self, _):
        upload = SimpleUploadedFile('cover.png', png_bytes(), content_type='image/png')
        res = self.instructor.post('/api/courses/', self._payload(thumbnail=upload), format='multipart')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertRegex(res.data['thumbnail'], r'^http://testserver/api/files/[0-9a-f-]{36}/$')
        stored = StoredFile.objects.get()
        self.assertEqual((stored.kind, stored.content_type), ('image', 'image/png'))
        served = APIClient().get(res.data['thumbnail'].replace('http://testserver', ''))
        self.assertEqual(served.status_code, 200)
        self.assertEqual(served['Content-Type'], 'image/png')
        self.assertEqual(served.content, png_bytes())

    def test_thumbnail_with_wrong_type_is_refused(self, _):
        fake = SimpleUploadedFile('cover.png', b'<script>alert(1)</script>', content_type='image/png')
        res = self.instructor.post('/api/courses/', self._payload(thumbnail=fake), format='multipart')
        self.assertEqual(res.status_code, 400)
        self.assertIn('not a valid image', str(res.data['thumbnail']))
        self.assertFalse(StoredFile.objects.exists())

    def test_thumbnail_too_large_is_refused(self, _):
        big = SimpleUploadedFile('cover.png', png_bytes() + b'0' * (2 * 1024 * 1024), content_type='image/png')
        res = self.instructor.post('/api/courses/', self._payload(thumbnail=big), format='multipart')
        self.assertEqual(res.status_code, 400)
        self.assertIn('maximum size is 2 MB', str(res.data['thumbnail']))

    def test_unknown_file_returns_404(self, _):
        self.assertEqual(APIClient().get('/api/files/00000000-0000-0000-0000-000000000000/').status_code, 404)

    # --- Longueurs, prix, vidéo de présentation ---

    def test_text_fields_have_a_maximum_length(self, _):
        res = self.instructor.post('/api/courses/', self._payload(title='x' * 121), format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('title', res.data)
        res = self.instructor.post('/api/courses/', self._payload(description='x' * 5001), format='json')
        self.assertIn('description', res.data)

    def test_line_breaks_count_as_one_character(self, signing_key):
        """
        This function checks that texts at their limit are saved in full when sent with two-character line breaks
        """
        limits = {'description': 5000, 'prerequisites': 2000, 'target_audience': 2000}
        texts = {field: ('x' * 99 + '\n') * (limit // 100 - 1) + 'x' * 100 for field, limit in limits.items()}
        sent = {field: text.replace('\n', '\r\n') for field, text in texts.items()}
        for body_format in ('json', 'multipart'):
            title = f'Line breaks {body_format}'
            res = self.instructor.post('/api/courses/', self._payload(title=title, **sent), format=body_format)
            self.assertEqual(res.status_code, 201, res.data)
            course = Course.objects.get(pk=res.data['id'])
            for field, limit in limits.items():
                self.assertEqual(getattr(course, field), texts[field])
                self.assertEqual(len(texts[field]), limit)

        for field, text in sent.items():
            res = self.instructor.post('/api/courses/', self._payload(**{field: text + 'x'}), format='json')
            self.assertEqual(res.status_code, 400)
            self.assertIn(field, res.data)

    def test_courses_with_the_same_title_get_numbered_slugs(self, signing_key):
        """
        This function checks that a title already used creates the course with the next free slug
        """
        slugs = []
        for title in ('Same title', 'Same title', 'same  TITLE!'):
            res = self.instructor.post('/api/courses/', self._payload(title=title), format='json')
            self.assertEqual(res.status_code, 201, res.data)
            slugs.append(res.data['slug'])
        self.assertEqual(slugs, ['same-title', 'same-title-2', 'same-title-3'])

    def test_slug_of_reserved_or_non_latin_titles(self, signing_key):
        """
        This function checks that a slug is never an API route name and never empty
        """
        for title, slug in (('Manage', 'manage-2'), ('Search', 'search-2'), ('\u0628\u0631\u0645\u062c\u0629', 'course')):
            res = self.instructor.post('/api/courses/', self._payload(title=title), format='json')
            self.assertEqual(res.status_code, 201, res.data)
            self.assertEqual(res.data['slug'], slug)

    def test_renaming_a_course_keeps_its_slug(self, signing_key):
        """
        This function checks that taking the title of another course neither fails nor changes the link
        """
        self.instructor.post('/api/courses/', self._payload(title='First'), format='json')
        self.instructor.post('/api/courses/', self._payload(title='Second'), format='json')
        res = self.instructor.patch('/api/courses/second/', {'title': 'First'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['slug'], 'second')

    def test_title_and_subtitle_at_their_limit_are_saved_in_full(self, signing_key):
        """
        This function checks that a title of 120 and a subtitle of 200 characters are saved in full, even twice
        """
        title, subtitle = 'word ' * 23 + 'title', 'word ' * 38 + 'a subtitle'
        self.assertEqual((len(title), len(subtitle)), (120, 200))
        for slug_length in (120, 122):
            res = self.instructor.post('/api/courses/', self._payload(title=title, subtitle=subtitle), format='json')
            self.assertEqual(res.status_code, 201, res.data)
            course = Course.objects.get(pk=res.data['id'])
            self.assertEqual((course.title, course.subtitle, len(course.slug)), (title, subtitle, slug_length))
        res = self.instructor.post('/api/courses/', self._payload(subtitle=subtitle + 'x'), format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('subtitle', res.data)

    def test_longest_title_creates_course_with_full_slug(self, _):
        """
        This function checks that a 120-character title creates the course with a 120-character slug
        """
        title = 'Advanced Python ' + 'x' * 104
        res = self.instructor.post('/api/courses/', self._payload(title=title), format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(len(res.data['slug']), 120)

    def test_free_course_and_negative_price(self, _):
        free = self.instructor.post('/api/courses/', self._payload(price='0'), format='json')
        self.assertEqual(free.status_code, 201)
        negative = self.instructor.post('/api/courses/', self._payload(price='-1'), format='json')
        self.assertEqual(negative.status_code, 400)

    def test_promo_video_must_be_youtube_or_vimeo(self, _):
        payload = self._payload(promo_video_url='https://example.com/a.mp4')
        bad = self.instructor.post('/api/courses/', payload, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertIn('YouTube or Vimeo', str(bad.data['promo_video_url']))
        payload = self._payload(promo_video_url='https://youtu.be/xkZMUX_oQX4')
        ok = self.instructor.post('/api/courses/', payload, format='json')
        self.assertEqual(ok.status_code, 201)

    # --- Leçons ---

    def _lesson(self, **extra):
        return {'module': str(self.module.id), 'title': 'L', 'lesson_type': 'VIDEO', 'order': 1, **extra}

    def test_article_lesson_requires_content(self, _):
        res = self.instructor.post('/api/lessons/', self._lesson(lesson_type='ARTICLE', content=' '), format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('content', res.data)
        ok = self.instructor.post('/api/lessons/', self._lesson(lesson_type='ARTICLE', content='Hi'), format='json')
        self.assertEqual(ok.status_code, 201)

    def test_lesson_video_link_is_validated(self, _):
        lesson = Lesson.objects.create(module=self.module, title='L', order=1)
        bad_link = {'lesson': str(lesson.id), 'title': 'v', 'video_url': 'https://www.youtube.com/watch?v=bad'}
        bad = self.instructor.post('/api/videos/', bad_link, format='json')
        self.assertEqual(bad.status_code, 400)
        ok = self.instructor.post('/api/videos/', {'lesson': str(lesson.id), 'title': 'v', 'provider': 'OTHER',
                                                   'video_url': 'https://vimeo.com/123456789'}, format='json')
        self.assertEqual(ok.status_code, 201, ok.data)
        self.assertEqual((ok.data['provider'], ok.data['external_id']), ('VIMEO', '123456789'))

    def test_reorder_lessons(self, _):
        a = Lesson.objects.create(module=self.module, title='A', order=1)
        b = Lesson.objects.create(module=self.module, title='B', order=2)
        c = Lesson.objects.create(module=self.module, title='C', order=3)
        url = f'/api/modules/{self.module.id}/reorder-lessons/'
        res = self.instructor.post(url, {'ids': [str(c.id), str(a.id), str(b.id)]}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        titles = Lesson.objects.filter(module=self.module).order_by('order').values_list('title', flat=True)
        self.assertEqual(list(titles), ['C', 'A', 'B'])
        # Liste incomplète refusée ; autre instructeur refusé
        self.assertEqual(self.instructor.post(url, {'ids': [str(a.id)]}, format='json').status_code, 400)
        all_ids = {'ids': [str(a.id), str(b.id), str(c.id)]}
        self.assertEqual(self.other.post(url, all_ids, format='json').status_code, 403)

    def test_reorder_modules(self, _):
        m2 = Module.objects.create(course=self.course, title='M2', order=2)
        res = self.admin.post(f'/api/courses/{self.course.slug}/reorder-modules/',
                              {'ids': [str(m2.id), str(self.module.id)]}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(Module.objects.get(pk=m2.pk).order, 1)

    # --- Brouillons masqués ---

    def test_draft_lessons_and_modules_are_hidden_from_learners(self, _):
        Lesson.objects.create(module=self.module, title='Visible', order=1, is_published=True)
        Lesson.objects.create(module=self.module, title='Hidden', order=2, is_published=False)
        Module.objects.create(course=self.course, title='Draft module', order=2, is_published=False)
        Resource.objects.create(course=self.course, title='Draft', external_url='https://x.io/a', is_published=False)

        data = self.student.get(f'/api/courses/{self.course.slug}/').data
        self.assertEqual([m['title'] for m in data['modules']], ['M1'])
        self.assertEqual([lesson['title'] for lesson in data['modules'][0]['lessons']], ['Visible'])
        self.assertEqual(data['resources'], [])

        owner = self.instructor.get(f'/api/courses/{self.course.slug}/').data
        self.assertEqual(len(owner['modules']), 2)
        self.assertEqual(len(owner['modules'][0]['lessons']), 2)

    # --- Pièces jointes ---

    def test_lesson_attachment_upload(self, _):
        lesson = Lesson.objects.create(module=self.module, title='L', order=1, is_published=True)
        pdf = SimpleUploadedFile('slides.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        res = self.instructor.post('/api/resources/', {'lesson': str(lesson.id), 'title': 'Slides', 'file': pdf,
                                                       'is_published': 'true'}, format='multipart')
        self.assertEqual(res.status_code, 201, res.data)
        resource = Resource.objects.get()
        self.assertTrue(resource.external_url.startswith('http://testserver/api/files/'))
        self.assertEqual(resource.file_size_bytes, len(b'%PDF-1.4 test'))
        lesson_data = self.student.get(f'/api/courses/{self.course.slug}/').data['modules'][0]['lessons'][0]
        self.assertEqual([r['title'] for r in lesson_data['resources']], ['Slides'])

    def test_attachment_rules(self, _):
        lesson = Lesson.objects.create(module=self.module, title='L', order=1)
        exe = SimpleUploadedFile('virus.exe', b'MZ...', content_type='application/octet-stream')
        res = self.instructor.post('/api/resources/', {'lesson': str(lesson.id), 'title': 'X', 'file': exe},
                                   format='multipart')
        self.assertEqual(res.status_code, 400)
        self.assertIn('Unsupported file type', str(res.data))
        fake_pdf = SimpleUploadedFile('a.pdf', b'not a pdf', content_type='application/pdf')
        res = self.instructor.post('/api/resources/', {'lesson': str(lesson.id), 'title': 'X', 'file': fake_pdf},
                                   format='multipart')
        self.assertEqual(res.status_code, 400)
        pdf = SimpleUploadedFile('a.pdf', b'%PDF-1.4', content_type='application/pdf')
        res = self.other.post('/api/resources/', {'lesson': str(lesson.id), 'title': 'X', 'file': pdf},
                              format='multipart')
        self.assertEqual(res.status_code, 403)
        link = {'lesson': str(lesson.id), 'title': 'X', 'external_url': 'https://x.io'}
        self.assertEqual(self.student.post('/api/resources/', link, format='json').status_code, 403)

    # --- Inscription gratuite ---

    def test_free_enrolment(self, _):
        free = Course.objects.create(category=self.category, title='Free', description='d', price='0',
                                     user_id=INSTRUCTOR_ID, status='published')
        add_published_lesson(free)
        res = self.student.post(f'/api/courses/{free.slug}/enroll/')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(Enrollment.objects.filter(user_id=STUDENT_ID, course=free).exists())
        self.assertEqual(self.student.post(f'/api/courses/{free.slug}/enroll/').status_code, 200)

    def test_paid_course_cannot_be_enrolled_for_free(self, _):
        Lesson.objects.create(module=self.module, title='L', order=1)
        res = self.student.post(f'/api/courses/{self.course.slug}/enroll/')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['code'], 'not_free')
        self.assertEqual(APIClient().post(f'/api/courses/{self.course.slug}/enroll/').status_code, 401)

    # --- Suppression ---

    def test_delete_course_without_orders_removes_everything(self, _):
        lesson = Lesson.objects.create(module=self.module, title='L', order=1)
        Resource.objects.create(lesson=lesson, title='R', external_url='https://x.io/r')
        res = self.instructor.delete(f'/api/courses/{self.course.slug}/')
        self.assertEqual(res.status_code, 204)
        self.assertFalse(Module.objects.exists() or Lesson.objects.exists() or Resource.objects.exists())
