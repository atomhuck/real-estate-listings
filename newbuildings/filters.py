from django import forms
import django_filters
import re
from django.utils.translation import gettext as _
from django.utils.html import format_html
from .models import Building
from urllib.parse import quote, unquote


class NumberInput(forms.widgets.TextInput):
    def format_value(self, value):
        try:
            # Форматируем число с разделителями
            formatted_value = '{:,.0f}'.format(float(value)).replace(',', ' ')
        except (TypeError, ValueError):
            formatted_value = ''
        return formatted_value


def clean_price_value(value):
    return re.sub(r'[^\d]', '', value or '')


class BuildingFilter(django_filters.FilterSet):
    name_text = django_filters.CharFilter(
        field_name='name_text',
        lookup_expr='icontains',
        widget=forms.TextInput(attrs={
            'placeholder': _('Название ЖК'),
            'class': 'form-control',
            'name': 'name_text',
            'autocomplete': 'off',
        }),
        label=_("Название ЖК")
    )

    price__gt = django_filters.NumberFilter(
        field_name='price',
        lookup_expr='gt',
        widget=NumberInput(attrs={
            'placeholder': _('От'),
            'class': 'form-control',
            'id': 'form_rub',
            'name': 'price__gt',
            'oninput': 'formatNumber(this)'
        }),
        label=_("Сумма в рублях")
    )
    price__lt = django_filters.NumberFilter(
        field_name='price',
        lookup_expr='lt',
        widget=NumberInput(attrs={
            'placeholder': _('До'),
            'class': 'form-control',
            'name': 'price__lt',
            'oninput': 'formatNumber(this)'
        }),
        label=_("Сумма в рублях")
    )

    def __init__(self, data=None, *args, **kwargs):
        if data is not None:
            data = data.copy()
            # Преобразуем значения price__gt и price__lt в ссылке
            if 'price__gt' in data:
                price_gt = data['price__gt']
                if price_gt:
                    # Удаляем символ "+"
                    data['price__gt'] = clean_price_value(price_gt)
            if 'price__lt' in data:
                price_lt = data['price__lt']
                if price_lt:
                    # Удаляем символ "+"
                    data['price__lt'] = clean_price_value(price_lt)
        super().__init__(data, *args, **kwargs)

    class Meta:
        model = Building
        fields = ['name_text', 'price']
