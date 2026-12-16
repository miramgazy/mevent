from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('system_settings', '0004_remove_systemsettings_iiko_api_login_encrypted_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='systemsettings',
            name='waba_selected_template_name',
            field=models.CharField(blank=True, default='', max_length=128, verbose_name='Шаблон подтверждения банкета'),
        ),
        migrations.AlterField(
            model_name='systemsettings',
            name='waba_selected_template_language',
            field=models.CharField(blank=True, default='ru', max_length=20, verbose_name='Язык шаблона подтверждения'),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='waba_template_mappings',
            field=models.JSONField(blank=True, default=dict, verbose_name='Маппинг переменных шаблона подтверждения'),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='waba_reset_template_name',
            field=models.CharField(blank=True, default='', max_length=128, verbose_name='Шаблон сброса пароля'),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='waba_reset_template_language',
            field=models.CharField(blank=True, default='ru', max_length=20, verbose_name='Язык шаблона сброса пароля'),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='waba_reset_template_mappings',
            field=models.JSONField(blank=True, default=dict, verbose_name='Маппинг переменных шаблона сброса пароля'),
        ),
    ]
