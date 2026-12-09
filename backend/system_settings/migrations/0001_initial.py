from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='SystemSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('waba_enabled', models.BooleanField(default=False, verbose_name='WABA включён')),
                ('waba_api_version', models.CharField(default='v22.0', max_length=16, verbose_name='Версия Meta Graph API')),
                ('waba_access_token_encrypted', models.TextField(blank=True, default='', verbose_name='Зашифрованный Meta Access Token')),
                ('waba_account_id', models.CharField(blank=True, default='', max_length=64, verbose_name='WhatsApp Business Account ID (WABA ID)')),
                ('waba_selected_phone_id', models.CharField(blank=True, default='', max_length=64, verbose_name='Выбранный Phone Number ID')),
                ('waba_selected_phone_display', models.CharField(blank=True, default='', max_length=64, verbose_name='Выбранный номер телефона')),
                ('waba_selected_template_name', models.CharField(blank=True, default='', max_length=128, verbose_name='Шаблон по умолчанию')),
                ('waba_selected_template_language', models.CharField(blank=True, default='ru', max_length=20, verbose_name='Язык шаблона')),
                ('waba_phones_cache', models.JSONField(blank=True, default=list, verbose_name='Кэш телефонов WABA')),
                ('waba_templates_cache', models.JSONField(blank=True, default=list, verbose_name='Кэш шаблонов WABA')),
                ('waba_last_synced_at', models.DateTimeField(blank=True, null=True)),
                ('waba_last_error', models.TextField(blank=True, default='')),
                ('email_enabled', models.BooleanField(default=False, verbose_name='Использовать SMTP-настройки из БД')),
                ('email_host', models.CharField(blank=True, default='smtp.gmail.com', max_length=255, verbose_name='SMTP сервер')),
                ('email_port', models.PositiveIntegerField(default=587, verbose_name='SMTP порт')),
                ('email_use_tls', models.BooleanField(default=True, verbose_name='Использовать TLS')),
                ('email_use_ssl', models.BooleanField(default=False, verbose_name='Использовать SSL')),
                ('email_host_user', models.CharField(blank=True, default='', max_length=255, verbose_name='SMTP логин / Email')),
                ('email_host_password_encrypted', models.TextField(blank=True, default='', verbose_name='Зашифрованный SMTP пароль')),
                ('default_from_email', models.CharField(blank=True, default='', max_length=255, verbose_name='Email отправителя (From)')),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Системные настройки',
                'verbose_name_plural': 'Системные настройки',
            },
        ),
    ]
