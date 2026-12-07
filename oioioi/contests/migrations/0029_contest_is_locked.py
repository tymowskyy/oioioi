from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("contests", "0028_probleminstance_execution_mode"),
    ]

    operations = [
        migrations.AddField(
            model_name="contest",
            name="is_locked",
            field=models.BooleanField(default=False, verbose_name="is locked"),
        ),
    ]
