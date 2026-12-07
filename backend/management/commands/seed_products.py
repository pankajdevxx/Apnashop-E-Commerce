from django.core.management.base import BaseCommand

from backend.catalog_seed import seed_catalog_products


class Command(BaseCommand):
    help = "Seed the ApnaShop product catalog idempotently."

    def add_arguments(self, parser):
        parser.add_argument("--per-category", type=int, default=50)

    def handle(self, *args, **options):
        count = seed_catalog_products(per_category=options["per_category"])
        self.stdout.write(self.style.SUCCESS(f"Catalog seed ensured ({count} SKUs checked)."))
