from django import forms
from django.utils.translation import gettext as _

from phonenumber_field.formfields import PhoneNumberField

from .models import Person


class PersonForm(forms.ModelForm):
    phone_number = PhoneNumberField(widget=forms.TextInput(attrs={'placeholder': _('Номер телефона'), 'class': _('form-control'), 'id': _('validationTooltip04')}),
                                    max_length=12,
                                    label=_("Phone number"), required=True, initial='+7')
    name = forms.CharField(widget=forms.TextInput(attrs={'placeholder': _('Иван'), 'class': _('form-control'), 'id': _('validationTooltip01')}),
                           max_length=50,
                           required=True,
                           label=_("Ваше имя"))
    lastname = forms.CharField(widget=forms.TextInput(attrs={'placeholder': _('Иванов'), 'class': _('form-control'), 'id': _('validationTooltip03')}),
                           max_length=50,
                           required=True,
                           label=_("Ваша фамилия"))
    middle_name = forms.CharField(widget=forms.TextInput(attrs={'placeholder': _('Иванович'), 'class': _('form-control'), 'id': _('validationTooltip02')}),
                           max_length=50,
                           required=True,
                           label=_("Ваше отчество"))
    time_of_calling = forms.DateTimeField(
                            input_formats=['%d/%m/%Y %H:%M'],
                            widget=forms.DateTimeInput(attrs={
                            'class': 'form-control datetimepicker-input',
                            'data-target': '#datetimepicker1',
                            'id': _('validationTooltip05')}),
                            required=False)
    comment_text = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-control', 'id': _('validationTooltip02'), 'rows': 2}),
                                  max_length=300,
                                  required=False,
                                  label=_("Ваш комментарий к специалисту..."))
    building = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'id': _('validationTooltip02')}),
        max_length=300,
        required=False
    )
    from_email = forms.EmailField(widget=forms.TextInput(attrs={'placeholder': _('name@example.org'), 'class': _('form-control'), 'id': _('validationTooltip02')}),
                           max_length=30,
                           required=True,
                           label=_("Email"))

    class Meta:
        model = Person
        fields = ('name', 'lastname', 'middle_name', 'phone_number', 'time_of_calling', 'comment_text', 'building', 'from_email')
