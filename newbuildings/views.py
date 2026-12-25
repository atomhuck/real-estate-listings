from django.shortcuts import render, get_object_or_404
from django.views import generic
from django.utils import timezone
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Max

from django.core.mail import send_mail
import smtplib
import logging
from django.conf import settings

from rest_framework import generics
from django_filters.rest_framework import DjangoFilterBackend

from .models import Building, DescriptionBuild, Layout, Person
from .forms import PersonForm
from .filters import BuildingFilter

from geopy.geocoders import Nominatim
from geopy.exc import GeocoderServiceError, GeocoderTimedOut

from django.utils.text import get_valid_filename


from urllib.parse import quote, unquote


def get_building_location(address_text):
    try:
        latitude, longitude = [float(part.strip()) for part in address_text.split(',', 1)]
        return [float("{0:.6f}".format(latitude)), float("{0:.6f}".format(longitude))]
    except (AttributeError, TypeError, ValueError):
        pass

    try:
        geolocator = Nominatim(user_agent="newbuildings", timeout=5)
        location = geolocator.geocode(address_text)
    except (GeocoderServiceError, GeocoderTimedOut, AttributeError):
        location = None

    if location:
        return [
            float("{0:.6f}".format(location.latitude)),
            float("{0:.6f}".format(location.longitude)),
        ]

    return [45.035470, 38.975313]


class IndexView(generic.ListView, LoginRequiredMixin):
    model = Building
    template_name = 'newbuildings/index.html'
    context_object_name = "buildings"
    paginate_by = 12
    filterset_class = BuildingFilter

    def get(self, request, *args, **kwargs):
        data = request.GET.copy()
        if 'price__gt' in data:
            data['price__gt'] = data['price__gt'].replace(' ', '').replace(',', '')
        if 'price__lt' in data:
            data['price__lt'] = data['price__lt'].replace(' ', '').replace(',', '')

        filtered = BuildingFilter(data, Building.objects.all())

        # Обработка символа "+" в GET-параметрах
        data = filtered.form.data.copy()
        if 'price__gt' in data:
            data['price__gt'] = data['price__gt'].replace(' ', '')
        if 'price__lt' in data:
            data['price__lt'] = data['price__lt'].replace(' ', '')

        filtered.form.data = data

        paginator = Paginator(filtered.qs, 12)
        page_number = request.GET.get('page')

        try:
            page_obj = paginator.page(page_number)
        except PageNotAnInteger:
            page_obj = paginator.page(1)
        except EmptyPage:
            page_obj = paginator.page(paginator.num_pages)

        building_names = Building.objects.order_by('name_text').values_list('name_text', flat=True).distinct()
        price_max = Building.objects.aggregate(price_max=Max('price')).get('price_max') or 0

        return render(request, self.template_name, {
            'filter': filtered,
            'page_obj': page_obj,
            'building_names': building_names,
            'price_min': 0,
            'price_max': price_max,
        })



logger = logging.getLogger(__name__)


def notify_request(form, building=None):
    data = form.cleaned_data
    source = 'Building: {}'.format(building.name_text) if building is not None else 'Источник: общая форма консультации'
    message = (
        'Сообщение: {comment_text}\nОтправитель: {lastname} {name} {middle_name}\n'
        'Время в которое нужно позвонить: {time_of_calling}\n'
        'Номер телефона: {phone_number}\nПочта: {from_email}\n'
    ).format(**data) + source
    try:
        sent = send_mail('Кто-то заполнил форму! Бегом смотреть!', message,
                         settings.DEFAULT_FROM_EMAIL, settings.LEAD_RECIPIENTS,
                         fail_silently=False)
    except (smtplib.SMTPException, OSError) as exc:
        logger.error('Lead notification failed (%s)', type(exc).__name__)
    else:
        if not sent:
            logger.error('No lead notification sent')


def detail(request, building_id):
    build = get_object_or_404(Building, pk=building_id)
    location = get_building_location(build.address_text)

    if request.method == "POST":
        form = PersonForm(request.POST)
        if form.is_valid():
            form.save()
            notify_request(form, build)
            messages.success(request, 'Форма была отправлена!')
            return HttpResponseRedirect(reverse('detail', args=(building_id,)))
        else:
            messages.success(request, 'Проверьте корректность данных!')
    else:
        form = PersonForm()

    return render(request, 'newbuildings/detail.html', {'build': build, 'form': form, 'location': location, 'maps_key': settings.YANDEX_MAPS_KEY})


def forma(request):
    if request.method == "POST":
        form = PersonForm(request.POST)
        if form.is_valid():
            form.save()
            notify_request(form)
            messages.success(request, 'Форма была отправлена!')
            return HttpResponseRedirect(reverse('form'))
        messages.success(request, 'Проверьте корректность данных!')
    else:
        form = PersonForm()
    return render(request, 'newbuildings/form.html', {'form': form})
