from django.core.management.base import BaseCommand
from dashboard.services.cleanup_service import FileCleanupService


class Command(BaseCommand):
    help = 'Purges uploaded customer document files and thumbnails for delivered/cancelled orders past the retention period.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=None,
            help='Override retention days threshold (e.g. --days 2)'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Run cleanup even if enable_auto_cleanup is disabled in shop settings'
        )

    def handle(self, *args, **options):
        days = options.get('days')
        force = options.get('force')

        self.stdout.write(self.style.NOTICE("Starting document privacy cleanup..."))
        result = FileCleanupService.cleanup_expired_files(days=days, force=force)

        if result['success']:
            self.stdout.write(
                self.style.SUCCESS(
                    f"[OK] {result['message']} (Purged: {result['purged_files_count']} files, Orders: {result['orders_affected']})"
                )
            )
        else:
            self.stdout.write(self.style.WARNING(f"[SKIPPED] {result['message']}"))
