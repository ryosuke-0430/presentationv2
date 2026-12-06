from shared.backend.server import create_app
from apps.app_b.business import CONFIG
from apps.app_b.workflow import build_review_workflow, REVIEW_URL, REVIEW_URI
app = create_app(CONFIG, workflow_factory=build_review_workflow, extra_resources={REVIEW_URI: REVIEW_URL})
