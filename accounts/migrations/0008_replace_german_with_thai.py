from django.db import migrations


def _normalize_codes(value):
    codes = [c.strip() for c in (value or '').split(',') if c.strip()]
    normalized = []
    for code in codes:
        converted = 'th' if code == 'de' else code
        if converted not in normalized:
            normalized.append(converted)
    return ','.join(normalized)


def forward_replace_german_with_thai(apps, schema_editor):
    Profile = apps.get_model('accounts', 'Profile')
    for profile in Profile.objects.all().iterator():
        changed = False
        if profile.native_lang == 'de':
            profile.native_lang = 'th'
            changed = True
        normalized_learning = _normalize_codes(profile.learning_langs)
        if normalized_learning != (profile.learning_langs or ''):
            profile.learning_langs = normalized_learning
            changed = True
        if changed:
            profile.save(update_fields=['native_lang', 'learning_langs'])


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0007_alter_profile_native_lang'),
    ]

    operations = [
        migrations.RunPython(forward_replace_german_with_thai, migrations.RunPython.noop),
    ]
