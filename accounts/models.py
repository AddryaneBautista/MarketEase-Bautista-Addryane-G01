from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q


class CustomUser(AbstractUser):
    REQUIRED_FIELDS = []

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        STAFF = "STAFF", "Staff"
        VENDOR = "VENDOR", "Vendor"

    email = models.EmailField(blank=True, null=True)
    role = models.CharField(
        max_length=10, choices=Role.choices, default=Role.STAFF
    )

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        constraints = [
            models.CheckConstraint(
                condition=Q(role__in=["ADMIN", "STAFF", "VENDOR"]),
                name="ck_user_role",
            ),
        ]

    def __str__(self):
        return self.username

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        self.is_staff = self.is_superuser or self.role == self.Role.ADMIN
        super().save(*args, **kwargs)
