from shared.backend.server import create_app
from apps.app_a.business import CONFIG
app = create_app(CONFIG)
