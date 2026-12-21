from django.core.management.base import BaseCommand

from billing.defaults import DEFAULT_PLANS
from billing.models import Plan


class Command(BaseCommand):
    help = "Create or update the default plans (free, pro)."

    def handle(self, *args, **options):
        for data in DEFAULT_PLANS:
            plan, created = Plan.objects.update_or_create(name=data["name"], defaults=data)
            self.stdout.write(f"{'Created' if created else 'Updated'} plan: {plan.name}")
