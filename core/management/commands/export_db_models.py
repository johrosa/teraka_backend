from pathlib import Path

from django.core.management.base import CommandError, OutputWrapper
from django.core.management.commands.inspectdb import Command as InspectDBCommand


class Command(InspectDBCommand):
    help = "Export database models to a new file without overwriting existing files."

    def add_arguments(self, parser):
        super().add_arguments(parser)
        parser.add_argument(
            '--output',
            type=Path,
            required=True,
            help="Path to a new file for the generated models.",
        )

    def handle(self, **options):
        output_path = options.pop('output')
        try:
            output = output_path.open('x', encoding='utf-8')
        except FileExistsError as exc:
            raise CommandError(f"Refusing to overwrite {output_path}.") from exc
        except OSError as exc:
            raise CommandError(f"Could not create {output_path}: {exc.strerror}.") from exc

        stdout = self.stdout
        try:
            with output:
                self.stdout = OutputWrapper(output)
                super().handle(**options)
        except BaseException:
            output_path.unlink(missing_ok=True)
            raise
        finally:
            self.stdout = stdout

        self.stdout.write(self.style.SUCCESS(f"Models exported to {output_path}."))
