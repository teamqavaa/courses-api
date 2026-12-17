"""
Tests de l'email de confirmation d'inscription (enrollments/emails.py), envoyé par
PaymentService.fulfill_payment_success après validation de la transaction.
"""
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings

from carts.models import Cart
from cart_items.models import CartItem
from categories.models import Category
from courses.models import Course
from order_items.models import OrderItem
from orders.models import Order
from orders.services import CheckoutService
from payment_providers.models import PaymentProvider
from payments.models import Payment
from payments.services import PaymentService
from .models import Enrollment

USER_ID = '00000000-0000-0000-0000-0000000000c1'


@override_settings(FRONTEND_URL='https://ignite.test', DEFAULT_FROM_EMAIL='Ignite <no-reply@ignite.test>')
class EnrollmentConfirmationEmailTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name='Data')
        self.python = Course.objects.create(
            category=category, title='Python Basics', description='d', price='10.00',
            user_id='instructor', status='published',
        )
        self.sql = Course.objects.create(
            category=category, title='SQL Essentials', description='d', price='15.00',
            user_id='instructor', status='published',
        )
        self.provider = PaymentProvider.objects.create(name='Qavaa', code='QAVAA')

    def pay(self, courses, email='student@example.com'):
        order = Order.objects.create(user_id=USER_ID, user_email=email, total_amount='25.00')
        for course in courses:
            OrderItem.objects.create(order=order, course=course, price_paid=course.price)
        Payment.objects.create(order=order, provider=self.provider, amount='25.00', transaction_reference='tx_1')
        with self.captureOnCommitCallbacks(execute=True):
            PaymentService.fulfill_payment_success('tx_1', {'status': 'SUCCESS'}, amount_paid='25.00')
        return order

    def test_single_course_email(self):
        self.pay([self.python])
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['student@example.com'])
        self.assertEqual(message.from_email, 'Ignite <no-reply@ignite.test>')
        self.assertEqual(message.subject, "You're enrolled in Python Basics")
        self.assertIn(f'https://ignite.test/course/{self.python.slug}/learn', message.body)
        self.assertIn('https://ignite.test/dashboard/courses', message.body)
        self.assertIn('Total paid: $25.00 USD', message.body)
        self.assertIn('Order number: ', message.body)
        self.assertIn('https://ignite.test/refund-policy', message.body)

    def test_branded_html_version(self):
        self.python.title = 'Python <b>Basics</b>'
        self.python.save()
        self.pay([self.python, self.sql])
        html, mimetype = mail.outbox[0].alternatives[0]
        self.assertEqual(mimetype, 'text/html')
        self.assertIn('https://ignite.test/email-logo.png', html)
        for course in (self.python, self.sql):
            self.assertIn(f'href="https://ignite.test/course/{course.slug}/learn"', html)
        self.assertIn('$25.00 USD', html)
        self.assertIn('Python &lt;b&gt;Basics&lt;/b&gt;', html)

    def test_one_email_for_several_courses(self):
        self.pay([self.python, self.sql])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "You're enrolled in 2 courses")
        self.assertIn('Python Basics', mail.outbox[0].body)
        self.assertIn('SQL Essentials', mail.outbox[0].body)

    def test_only_new_enrollments_are_listed(self):
        Enrollment.objects.create(user_id=USER_ID, course=self.python)
        self.pay([self.python, self.sql])
        self.assertEqual(mail.outbox[0].subject, "You're enrolled in SQL Essentials")
        self.assertNotIn('Python Basics', mail.outbox[0].body)

    def test_no_email_when_nothing_new(self):
        Enrollment.objects.create(user_id=USER_ID, course=self.python)
        self.pay([self.python])
        self.assertEqual(mail.outbox, [])

    def test_no_email_without_address(self):
        self.pay([self.python], email=None)
        self.assertEqual(mail.outbox, [])
        self.assertTrue(Enrollment.objects.filter(user_id=USER_ID, course=self.python).exists())

    def test_already_paid_sends_nothing_more(self):
        self.pay([self.python])
        with self.captureOnCommitCallbacks(execute=True):
            PaymentService.fulfill_payment_success('tx_1', {'status': 'SUCCESS'}, amount_paid='25.00')
        self.assertEqual(len(mail.outbox), 1)

    def test_send_failure_keeps_payment_and_enrollment(self):
        with mock.patch('enrollments.emails.EmailMultiAlternatives.send', side_effect=OSError('SMTP down')), \
                self.assertLogs('enrollments.emails', level='ERROR'):
            order = self.pay([self.python])
        order.refresh_from_db()
        self.assertEqual(order.status, Order.OrderStatus.PAID)
        self.assertTrue(Enrollment.objects.filter(user_id=USER_ID, course=self.python).exists())

    def test_checkout_stores_email_from_token(self):
        cart = Cart.objects.create(user_id=USER_ID)
        CartItem.objects.create(cart=cart, course=self.python)
        order = CheckoutService.create_order_from_cart(cart, user_email='student@example.com', user_role='student')
        self.assertEqual(order.user_email, 'student@example.com')
        self.assertEqual(order.user_role, 'student')
