import uuid
from django.db import models
from django.conf import settings
from courses.models import Course
from  orders.models import Order



class OrderItem(models.Model):
    """Ligne de commande individuelle (prix fige par cours)."""
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Identifiant UUID"
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name="Order"
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.PROTECT,
        related_name='order_items',
        verbose_name="Course"
    )
    price_paid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Price paid (frozen)"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Created at"
    )

    class Meta:
        verbose_name = "Order item"
        verbose_name_plural = "Order items"
        constraints = [  # noqa: RUF012
            models.UniqueConstraint(
                fields=['order', 'course'],
                name='unique_course_per_order'
            )
        ]

    def __str__(self):
        return f"{self.course.title} - {self.price_paid}"

