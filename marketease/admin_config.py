from django.contrib.admin.apps import AdminConfig


class MarketEaseAdminConfig(AdminConfig):
    default_site = "marketease.admin.MarketEaseAdminSite"
