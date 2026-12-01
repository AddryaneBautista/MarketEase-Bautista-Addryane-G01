from functools import wraps

from django.contrib.admin import AdminSite
from django.shortcuts import render


class MarketEaseAdminSite(AdminSite):
    def has_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def admin_view(self, view, cacheable=False):
        protected_view = super().admin_view(view, cacheable=cacheable)

        @wraps(protected_view)
        def superuser_only(request, *args, **kwargs):
            if not (
                request.user.is_authenticated
                and request.user.is_active
                and request.user.is_superuser
            ):
                return render(request, "403.html", status=403)
            return protected_view(request, *args, **kwargs)

        return superuser_only
