from types import SimpleNamespace
from unittest.mock import patch

from django.core import mail
from django.test import SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   LEAD_RECIPIENTS=['test@example.org'])
class NotificationTests(SimpleTestCase):
    data = dict(name='Иван', lastname='Тест', middle_name='Иванович',
                phone_number='+79123456789', from_email='user@example.org',
                comment_text='Проверка')

    def setUp(self):
        save = patch('newbuildings.views.PersonForm.save')
        self.save = save.start()
        self.addCleanup(save.stop)

    def check_form(self, url, source):
        response = self.client.post(url, self.data)
        self.assertRedirects(response, url, fetch_redirect_response=False)
        self.save.assert_called_once_with()
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertTrue(message.to)
        for text in [source, 'Проверка', 'user@example.org', 'Тест Иван Иванович']:
            self.assertIn(text, message.body)

    def test_consultation(self):
        self.check_form(reverse('form'), 'общая форма консультации')

    @patch('newbuildings.views.get_object_or_404')
    def test_detail(self, get_building):
        get_building.return_value = SimpleNamespace(name_text='ЖК Тест', address_text='45,39')
        self.check_form(reverse('detail', args=[1]), 'ЖК Тест')

    def test_invalid(self):
        response = self.client.post(reverse('form'), {})
        self.assertEqual(response.status_code, 200)
        self.save.assert_not_called()
        self.assertFalse(mail.outbox)

    @patch('newbuildings.views.send_mail', side_effect=OSError)
    def test_mail_failure(self, send):
        with self.assertLogs('newbuildings.views', level='ERROR'):
            response = self.client.post(reverse('form'), self.data)
        self.assertEqual(response.status_code, 302)
        self.save.assert_called_once_with()
        send.assert_called_once()
