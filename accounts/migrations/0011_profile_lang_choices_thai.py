# Align Profile language field choices with LANG_CHOICES (Thai, not German) after parallel branches.

from django.db import migrations, models

_THAI_NATIVE = [
    ("", "— Select —"),
    ("en", "English"),
    ("zh", "Chinese"),
    ("es", "Spanish"),
    ("ja", "Japanese"),
    ("fr", "French"),
    ("ko", "Korean"),
    ("th", "Thai"),
]

_THAI_LEARNING = [
    ("", "— Optional —"),
    ("en", "English"),
    ("zh", "Chinese"),
    ("es", "Spanish"),
    ("ja", "Japanese"),
    ("fr", "French"),
    ("ko", "Korean"),
    ("th", "Thai"),
]


def _normalize_codes(value):
    codes = [c.strip() for c in (value or "").split(",") if c.strip()]
    normalized = []
    for code in codes:
        converted = "th" if code == "de" else code
        if converted not in normalized:
            normalized.append(converted)
    return ",".join(normalized)


def forward_de_to_th(apps, schema_editor):
    Profile = apps.get_model("accounts", "Profile")
    for profile in Profile.objects.all().iterator():
        changed = False
        if profile.native_lang == "de":
            profile.native_lang = "th"
            changed = True
        normalized_learning = _normalize_codes(profile.learning_langs)
        if normalized_learning != (profile.learning_langs or ""):
            profile.learning_langs = normalized_learning
            changed = True
        if changed:
            profile.save(update_fields=["native_lang", "learning_langs"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0010_merge_w2w_thai_onboarding"),
    ]

    operations = [
        migrations.RunPython(forward_de_to_th, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="profile",
            name="native_lang",
            field=models.CharField(
                blank=True,
                choices=_THAI_NATIVE,
                default="",
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="profile",
            name="learning_langs",
            field=models.CharField(
                blank=True,
                choices=_THAI_LEARNING,
                default="",
                help_text="One language you want to practice (same seven options as native language).",
                max_length=10,
            ),
        ),
    ]
