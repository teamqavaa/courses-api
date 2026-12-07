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
