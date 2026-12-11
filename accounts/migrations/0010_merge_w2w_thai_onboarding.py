# Merge parallel branches: W2WMatchRequest, German→Thai data migration, onboarding unset defaults.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0007_w2wmatchrequest"),
        ("accounts", "0008_replace_german_with_thai"),
        ("accounts", "0009_profile_native_lang_level_unset_defaults"),
    ]

    operations = []
