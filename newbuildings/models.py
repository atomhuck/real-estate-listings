from django.db import models
from django.utils import timezone

from phonenumber_field.modelfields import PhoneNumberField


class Building(models.Model):
    name_text = models.CharField(max_length=200)
    price = models.IntegerField(default=0)
    pub_date = models.DateTimeField('date published')
    address_text = models.CharField(max_length=200)
    layout_text = models.CharField(max_length=200)
    builder = models.CharField(max_length=200)
    img = models.ImageField(upload_to='images/', height_field=None, width_field=None, max_length=None)

    def __str__(self):
        return self.name_text

    @property
    def img_url(self):
        url_img = self.img.url.split(r'/')[-1]
        return '/media/images/' + ''.join(url_img)


class DescriptionBuild(models.Model):
    building = models.ForeignKey(Building, on_delete=models.CASCADE)
    area_text = models.CharField(max_length=200)
    floors = models.IntegerField(default=0)
    type_of_house_text = models.CharField(max_length=200)
    description = models.TextField()
    parking_status_text = models.CharField(max_length=200)


class Layout(models.Model):
    building = models.ForeignKey(Building, on_delete=models.CASCADE)
    rooms = models.IntegerField(default=0)
    total_area = models.IntegerField(default=0)
    price = models.CharField(max_length=11)


class BuildingImage(models.Model):
    building = models.ForeignKey(Building, on_delete=models.CASCADE)
    images = models.ImageField(upload_to='images/imgs', height_field=None, width_field=None, max_length=None)


class Person(models.Model):
    name = models.CharField(max_length=50)
    lastname = models.CharField(max_length=50)
    middle_name = models.CharField(max_length=50)
    phone_number = PhoneNumberField(blank=True)
    time_of_calling = models.DateTimeField(null=True, blank=True, editable=True)
    comment_text = models.TextField()
    from_email = models.EmailField()

    def __str__(self):
        return f'{self.lastname} {self.name} {self.middle_name}'
