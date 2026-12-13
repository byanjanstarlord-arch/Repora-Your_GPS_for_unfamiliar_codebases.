"""
Repora Backend Standalone Test Runner
"""
import os
import sys

def run():
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        import django
        from django.test.utils import get_runner
        from django.conf import settings
        
        django.setup()
        TestRunner = get_runner(settings)
        test_runner = TestRunner(verbosity=2, interactive=False)
        failures = test_runner.run_tests([os.path.join(backend_dir, "tests")])
        sys.exit(bool(failures))
    except Exception as e:
        print(f"Error executing tests: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run()
