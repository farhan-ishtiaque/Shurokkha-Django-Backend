from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from emergencyReport.escalation_service import check_and_escalate_moderate_cases
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Check and escalate moderate medical cases that have been pending for more than 10 minutes'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be escalated without actually doing it',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Starting escalation check... (dry_run={dry_run})'
            )
        )

        try:
            results = check_and_escalate_moderate_cases(dry_run=dry_run)
            
            if results:
                escalated_count = len(results)
                self.stdout.write(
                    self.style.WARNING(
                        f'{"Would escalate" if dry_run else "Escalated"} {escalated_count} moderate cases:'
                    )
                )
                for result in results:
                    self.stdout.write(f"  - Report {result['report_id']}: {result['action']}")
            else:
                self.stdout.write(
                    self.style.SUCCESS('No moderate cases require escalation at this time')
                )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error during escalation check: {str(e)}')
            )
            logger.error(f"Escalation command failed: {str(e)}")
            raise