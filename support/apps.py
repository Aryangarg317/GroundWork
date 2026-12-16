from django.apps import AppConfig


class SupportConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'support'

    def ready(self):
        import os
        import sys

        is_runserver = 'runserver' in sys.argv
        is_gunicorn = os.path.basename(sys.argv[0]).startswith('gunicorn')
        if is_gunicorn and os.environ.get('ENABLE_DRAFT_WORKER') != 'true':
            return
        if not (is_runserver or is_gunicorn):
            return

        from support.worker import start_worker
        start_worker()
