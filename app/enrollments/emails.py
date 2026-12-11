"""
Email de confirmation d'inscription, envoyé quand un paiement validé crée des inscriptions
(payments/services.py : fulfill_payment_success).

L'adresse est celle de la commande (Order.user_email, figée au checkout depuis le token SSO).
Un échec d'envoi est seulement journalisé : il ne remet jamais en cause le paiement ni l'inscription.
Texte en anglais (visible par l'utilisateur).
"""
import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

# Politique de remboursement (identique à contents-lab, lib/refundPolicy.ts)
REFUND_CONTACT = 'support@learn2ignite.com'


def send_enrollment_confirmation(order, courses):
    """Envoie un email unique listant les cours auxquels l'utilisateur vient d'être inscrit."""
    courses = list(courses)
    if not courses:
        return
    if not order.user_email:
        logger.warning("Confirmation d'inscription non envoyée : commande %s sans email", order.id)
        return

    base = settings.FRONTEND_URL
    lines = '\n'.join(f"- {course.title}\n  {base}/course/{course.slug}/learn" for course in courses)
    if len(courses) == 1:
        subject = f"You're enrolled in {courses[0].title}"
        intro = "You're now enrolled in the following course:"
    else:
        subject = f"You're enrolled in {len(courses)} courses"
        intro = "You're now enrolled in the following courses:"
    body = (
        "Hello,\n\n"
        "Thank you for your purchase on Qavaa Ignite!\n"
        f"{intro}\n\n"
        f"{lines}\n\n"
        f"Order number: {str(order.id)[:8]}\n"
        f"Total paid: ${order.total_amount} {order.currency}\n\n"
        f"You can start learning right away and find all your courses on your dashboard: {base}/dashboard/courses\n\n"
        f"30-day money-back guarantee: to request a refund, email {REFUND_CONTACT} within 30 days of your purchase "
        f"with your order number. Refund policy: {base}/refund-policy\n\n"
        "Happy learning,\n"
        "The Qavaa Ignite team"
    )
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.user_email],
        )
    except Exception:
        logger.exception(
            "Échec de l'envoi de la confirmation d'inscription pour la commande %s (vérifier la configuration EMAIL_*)",
            order.id,
        )
