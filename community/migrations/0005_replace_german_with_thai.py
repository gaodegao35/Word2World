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
    Post = apps.get_model('community', 'Post')
    for post in Post.objects.all().iterator():
        normalized = _normalize_codes(post.language)
        if normalized and normalized != (post.language or ''):
            post.language = normalized
            post.save(update_fields=['language'])


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0004_alter_post_language'),
    ]

    operations = [
        migrations.RunPython(forward_replace_german_with_thai, migrations.RunPython.noop),
    ]
