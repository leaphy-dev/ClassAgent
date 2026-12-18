from django.db import migrations


KEYS = (
    ("dify.api_base", "dify.chatflow.api_base"),
    ("dify.api_key", "dify.chatflow.api_key"),
)


def copy_settings(apps, source, target):
    RuntimeSetting = apps.get_model("core", "RuntimeSetting")

    for old_key, new_key in KEYS:
        source_key, target_key = (
            (old_key, new_key) if source == "old" else (new_key, old_key)
        )
        row = RuntimeSetting.objects.filter(pk=source_key).first()
        if row is None:
            continue
        if RuntimeSetting.objects.filter(pk=target_key).exists():
            continue
        RuntimeSetting.objects.create(
            key=target_key,
            group=row.group,
            value=row.value,
            is_secret=row.is_secret,
            updated_by_id=row.updated_by_id,
        )


def forwards(apps, schema_editor):
    copy_settings(apps, "old", "new")


def backwards(apps, schema_editor):
    copy_settings(apps, "new", "old")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
