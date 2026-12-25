from django.conf import settings
from django.urls import path
from rest_framework.settings import api_settings
from django.conf.urls.static import static
from django.views.generic import TemplateView

from . import views
from .models import Building

urlpatterns = [
    path('', views.IndexView.as_view(), name='index'),
    path('<int:building_id>/', views.detail, name='detail'),
    path('form/', views.forma, name='form'),
    path('robots.txt', TemplateView.as_view(template_name="newbuildings/robots.txt", content_type="text/plain")),
    path('sitemap.xml', TemplateView.as_view(template_name="newbuildings/sitemap.xml", content_type="application/xml"))
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
