import secrets
SECRET_KEY=secrets.token_urlsafe(48)
DEBUG=False
ALLOWED_HOSTS=['testserver','localhost','127.0.0.1']
DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}}
EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'
DEFAULT_FROM_EMAIL='fixture@example.invalid'
LEAD_RECIPIENTS=['fixture@example.invalid']
YANDEX_MAPS_KEY=''
USE_TZ=True
TIME_ZONE='Europe/Moscow'
ROOT_URLCONF='urls_lab'
MEDIA_URL='/media/'
STATIC_URL='/static/'
MEDIA_ROOT='/tmp/media'
INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.admin','django.contrib.staticfiles','django.contrib.humanize','rest_framework','django_filters','newbuildings']
MIDDLEWARE=['django.middleware.common.CommonMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware']
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
DEFAULT_AUTO_FIELD='django.db.models.AutoField'
PHONENUMBER_DEFAULT_REGION='RU'

import os,pathlib
if os.environ.get('REFERENCE_MYSQL')=='synthetic-only':
 DATABASES={'default':{'ENGINE':'django.db.backends.mysql','HOST':'reference-db','PORT':3306,'NAME':'estate_reference','USER':'fixture','PASSWORD':pathlib.Path('/run/secrets/refapp').read_text().strip(),'CONN_MAX_AGE':60,'OPTIONS':{'charset':'utf8mb4'}}}
LANGUAGE_CODE='ru-ru'
