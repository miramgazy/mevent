from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0019_cafehall_banquetbooking_hall_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='banquetbooking',
            name='cancel_reason',
            field=models.CharField(blank=True, default='', max_length=255, verbose_name='Причина отмены (iiko)'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='external_number',
            field=models.CharField(blank=True, default='', max_length=100, verbose_name='Внешний номер (iiko)'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='guests_coming_time',
            field=models.DateTimeField(blank=True, null=True, verbose_name='Время прихода гостей'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='iiko_raw_data',
            field=models.JSONField(blank=True, default=dict, verbose_name='Исходные данные iiko'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='iiko_status',
            field=models.CharField(blank=True, default='', max_length=50, verbose_name='Статус в iiko'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='section_name',
            field=models.CharField(blank=True, default='', max_length=255, verbose_name='Зал (секция iiko)'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='should_remind',
            field=models.BooleanField(default=False, verbose_name='Напоминать (iiko)'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='table_ids',
            field=models.JSONField(blank=True, default=list, verbose_name='ID столов iiko'),
        ),
        migrations.AddField(
            model_name='banquetbooking',
            name='table_info',
            field=models.CharField(blank=True, default='', max_length=255, verbose_name='Столы'),
        ),
    ]
