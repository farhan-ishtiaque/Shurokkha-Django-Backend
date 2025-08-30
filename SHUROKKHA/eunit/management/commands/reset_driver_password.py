from django.core.management.base import BaseCommand
from eunit.models import eunitDriver

class Command(BaseCommand):
    help = 'Reset eunit driver password to plain text eunit123'

    def add_arguments(self, parser):
        parser.add_argument('username', type=str, help='Username of the driver')

    def handle(self, *args, **options):
        username = options['username']
        
        try:
            driver = eunitDriver.objects.get(username=username)
            driver.password = 'eunit123'
            driver.save()
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully reset password for {username} to "eunit123"'
                )
            )
        except eunitDriver.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f'Driver with username "{username}" not found')
            )
