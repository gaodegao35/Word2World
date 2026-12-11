# Align learning_langs with the same seven language codes as native_lang; normalize legacy rows.

from django.db import migrations, models

LANG_CODES = frozenset({"en", "zh", "es", "ja", "fr", "ko", "de"})


def normalize_learning_langs(apps, schema_editor):
    Profile = apps.get_model("accounts", "Profile")
    for p in Profile.objects.iterator():
        raw = (p.learning_langs or "").strip()
        if not raw:
            if p.learning_langs != "":
                p.learning_langs = ""
                p.save(update_fields=["learning_langs"])
            continue
        val = ""
        for part in raw.split(","):
            part = part.strip().lower()
            if part in LANG_CODES:
                val = part
                break
        if p.learning_langs != val:
            p.learning_langs = val
            p.save(update_fields=["learning_langs"])


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_merge_20260329_1642"),
    ]

    operations = [
        migrations.RunPython(normalize_learning_langs, noop_reverse),
        migrations.AlterField(
            model_name="profile",
            name="learning_langs",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "— Optional —"),
                    ("en", "English"),
                    ("zh", "Chinese"),
                    ("es", "Spanish"),
                    ("ja", "Japanese"),
                    ("fr", "French"),
                    ("ko", "Korean"),
                    ("de", "German"),
                ],
                default="",
                help_text="One language you want to practice (same seven options as native language).",
                max_length=10,
            ),
        ),
    ]
