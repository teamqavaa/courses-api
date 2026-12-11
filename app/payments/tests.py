import uuid
from types import SimpleNamespace

from django.test import SimpleTestCase

from payments.services import PaymentService


class QavaaRedirectTests(SimpleTestCase):
    def test_qavaa_renvoie_un_chemin_relatif(self):
        """L'URL de succès QAVAA ne doit pas cibler un domaine en dur (learn2ignite.com vs domaine de test)."""
        order = SimpleNamespace(id=uuid.uuid4())
        payment = SimpleNamespace(id=uuid.uuid4())

        data = PaymentService._dispatch_initiate_to_provider("QAVAA", order, payment)

        self.assertEqual(data['client_secret'], f"/qavaa?order_id={order.id}")


from unittest import mock  # noqa: E402

from django.test import TestCase  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from categories.models import Category  # noqa: E402
from courses.models import Course  # noqa: E402
from enrollments.models import Enrollment  # noqa: E402
from order_items.models import OrderItem  # noqa: E402
from orders.models import Order  # noqa: E402
from payment_providers.models import PaymentProvider  # noqa: E402
from payments.models import Payment  # noqa: E402
from django.core.exceptions import ValidationError  # noqa: E402
from payments.services import OrderAlreadyPaid  # noqa: E402
from payments.views import PaymentViewSet  # noqa: E402

USER_ID = '00000000-0000-0000-0000-0000000000d1'


class PaymentIdempotencyTests(TestCase):
    """Double clic sur Pay, retour arrière, carte refusée : jamais de double paiement ni de double inscription."""

    def setUp(self):
        category = Category.objects.create(name='Data')
        self.course = Course.objects.create(
            category=category, title='Python Basics', description='d', price='10.00',
            user_id='instructor', status='published',
        )
        PaymentProvider.objects.create(name='Qavaa', code='QAVAA', is_active=True)
        self.order = Order.objects.create(user_id=USER_ID, user_email='s@example.com', total_amount='10.00')
        OrderItem.objects.create(order=self.order, course=self.course, price_paid='10.00')

    def test_second_payment_on_paid_order_is_refused(self):
        PaymentService.initiate_payment(self.order.id, 'QAVAA')
        with self.assertRaises(OrderAlreadyPaid):
            PaymentService.initiate_payment(self.order.id, 'QAVAA')
        self.assertEqual(Payment.objects.filter(order=self.order).count(), 1)
        self.assertEqual(Enrollment.objects.filter(user_id=USER_ID, course=self.course).count(), 1)

    def test_failed_order_can_be_retried(self):
        self.order.status = Order.OrderStatus.FAILED
        self.order.save()
        PaymentService.initiate_payment(self.order.id, 'QAVAA')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.OrderStatus.PAID)
        self.assertEqual(Enrollment.objects.filter(user_id=USER_ID, course=self.course).count(), 1)

    def test_failed_payment_creates_no_enrollment(self):
        payment = Payment.objects.create(
            order=self.order, provider=PaymentProvider.objects.get(code='QAVAA'), amount='10.00',
            transaction_reference='tx_declined',
        )
        PaymentService.fulfill_payment_failure('tx_declined', {'status': 'declined'})
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(payment.status, Payment.PaymentStatus.FAILED)
        self.assertEqual(self.order.status, Order.OrderStatus.FAILED)
        self.assertFalse(Enrollment.objects.filter(user_id=USER_ID).exists())

    def test_replayed_success_notification_is_applied_once(self):
        Payment.objects.create(
            order=self.order, provider=PaymentProvider.objects.get(code='QAVAA'), amount='10.00',
            transaction_reference='tx_ok',
        )
        PaymentService.fulfill_payment_success('tx_ok', {}, amount_paid='10.00')
        PaymentService.fulfill_payment_success('tx_ok', {}, amount_paid='10.00')
        self.assertEqual(Enrollment.objects.filter(user_id=USER_ID, course=self.course).count(), 1)

    def test_cancelled_order_cannot_be_paid(self):
        self.order.status = Order.OrderStatus.CANCELLED
        self.order.save()
        with self.assertRaises(ValidationError):
            PaymentService.initiate_payment(self.order.id, 'QAVAA')
        self.assertFalse(Payment.objects.filter(order=self.order).exists())

    @mock.patch.object(PaymentViewSet, '_get_user_info_from_request', return_value=(USER_ID, 's@example.com', 'student'))
    def test_api_double_click_returns_409_already_paid(self, _user):
        client = APIClient()
        body = {'order_id': str(self.order.id), 'provider_code': 'QAVAA'}
        first = client.post('/api/payments/initiate/', body, format='json')
        second = client.post('/api/payments/initiate/', body, format='json')
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json(), {'detail': 'This order has already been paid.', 'code': 'already_paid'})
        self.assertEqual(Payment.objects.filter(order=self.order).count(), 1)


import threading  # noqa: E402

from django.db import connection  # noqa: E402
from django.test import TransactionTestCase  # noqa: E402


class ConcurrentPayClickTests(TransactionTestCase):
    """Deux clics simultanés sur Pay (deux requêtes en parallèle) : un seul paiement, une seule inscription."""

    def test_simultaneous_payments_charge_once(self):
        category = Category.objects.create(name='Data')
        course = Course.objects.create(
            category=category, title='Python Basics', description='d', price='10.00',
            user_id='instructor', status='published',
        )
        PaymentProvider.objects.create(name='Qavaa', code='QAVAA', is_active=True)
        order = Order.objects.create(user_id=USER_ID, user_email='s@example.com', total_amount='10.00')
        OrderItem.objects.create(order=order, course=course, price_paid='10.00')

        barrier = threading.Barrier(2)
        results = []

        def pay():
            barrier.wait()
            try:
                PaymentService.initiate_payment(order.id, 'QAVAA')
                results.append('paid')
            except OrderAlreadyPaid:
                results.append('already_paid')
            finally:
                connection.close()

        threads = [threading.Thread(target=pay) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sorted(results), ['already_paid', 'paid'])
        self.assertEqual(Payment.objects.filter(order=order).count(), 1)
        self.assertEqual(Enrollment.objects.filter(user_id=USER_ID, course=course).count(), 1)
