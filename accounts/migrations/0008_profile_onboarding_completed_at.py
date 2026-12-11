# Record profile setup completion; backfill existing users so they are not forced through onboarding.

from django.db import migrations, models
from django.utils import timezone


def backfill_onboarding_completed(apps, schema_editor):
    Profile = apps.get_model("accounts", "Profile")
    now = timezone.now()
    Profile.objects.filter(onboarding_completed_at__isnull=True).update(
        onboarding_completed_at=now
    )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0007_profile_learning_langs_seven_choices"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="onboarding_completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(backfill_onboarding_completed, noop_reverse),
    ]
