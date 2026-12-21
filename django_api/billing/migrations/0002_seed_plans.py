from django.db import migrations

PLANS = [
    {"name": "free", "price": "0.00", "currency": "USD", "interval": "none", "daily_scan_limit": 5, "chat_limit": 20},
    {"name": "pro", "price": "4.99", "currency": "USD", "interval": "month", "daily_scan_limit": 100, "chat_limit": 500},
]


def seed_plans(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    for data in PLANS:
        Plan.objects.update_or_create(name=data["name"], defaults=data)


def remove_plans(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    Plan.objects.filter(name__in=[p["name"] for p in PLANS], subscriptions__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]

    operations = [migrations.RunPython(seed_plans, remove_plans)]
