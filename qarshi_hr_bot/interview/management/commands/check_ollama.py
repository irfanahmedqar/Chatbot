"""`python manage.py check_ollama` - verify the Ollama server and list pulled models."""
from django.conf import settings
from django.core.management.base import BaseCommand

from interview.ollama_client import list_models, OllamaError


class Command(BaseCommand):
    help = "Check connectivity to the Ollama server and list available models."

    def handle(self, *args, **options):
        self.stdout.write(f"Ollama URL : {settings.OLLAMA_BASE_URL}")
        self.stdout.write(f"Configured : {settings.OLLAMA_MODEL}")
        try:
            models = list_models()
        except OllamaError as exc:
            self.stderr.write(self.style.ERROR(str(exc)))
            return
        if not models:
            self.stderr.write(self.style.WARNING("Connected, but no models are pulled. Run e.g. `ollama pull llama3.1`."))
            return
        self.stdout.write(self.style.SUCCESS("Pulled models:"))
        for m in models:
            marker = "  <-- configured" if m.split(":")[0] == settings.OLLAMA_MODEL.split(":")[0] else ""
            self.stdout.write(f"  - {m}{marker}")
        if settings.OLLAMA_MODEL.split(":")[0] not in [m.split(":")[0] for m in models]:
            self.stderr.write(self.style.WARNING(
                f"\nWARNING: configured OLLAMA_MODEL='{settings.OLLAMA_MODEL}' is NOT in the pulled list above. "
                f"Update OLLAMA_MODEL in your .env to one of them."
            ))
