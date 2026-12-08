#!/usr/bin/env bash
# Run only against prebuilt CityMind images and disposable local storage.
set -euo pipefail

repository=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
scratch=$(mktemp -d)
export COMPOSE_PROJECT_NAME="citymind-smoke-$(openssl rand -hex 8)"
export CITYMIND_API_VIEWER_KEY="$(openssl rand -hex 32)"
export CITYMIND_API_OPERATOR_KEY="$(openssl rand -hex 32)"

mkdir "$scratch/reports" "$scratch/evaluation"
cat > "$scratch/compose.smoke.yaml" <<'YAML'
services:
  dashboard:
    ports: !reset []
networks:
  citymind_frontend:
    internal: true
volumes:
  citymind_data:
    external: false
    name: ${COMPOSE_PROJECT_NAME}_data
YAML

compose=(docker compose --env-file /dev/null --project-directory "$scratch"
    -f "$repository/compose.yaml" -f "$scratch/compose.smoke.yaml")

cleanup() {
    local status=$?
    if (( status != 0 )); then
        "${compose[@]}" logs --no-color --tail 100 || true
    fi
    "${compose[@]}" down --volumes || status=1
    rm -rf -- "$scratch"
    exit "$status"
}
trap cleanup EXIT

"${compose[@]}" config --quiet
"${compose[@]}" up --no-build --pull never --wait --wait-timeout 120
"${compose[@]}" exec -T dashboard python - <<'PY'
import os
from pathlib import Path

from streamlit.testing.v1 import AppTest


dashboard = Path("src/citymind/dashboard")
workspace = AppTest.from_file(str(dashboard / "app.py"), default_timeout=30).run()
assert not workspace.exception and not workspace.error
assert any(item.value == "Backend connected" for item in workspace.success)
assert any(item.label == "Measurements" for item in workspace.metric)

for page in ("Air Quality", "Anomalies", "Incidents", "Investigations", "Observability", "Multi-City"):
    workspace.button(key=f"nav_{page}").click().run()
    assert not workspace.exception and not workspace.error, page
    assert workspace.session_state.workspace_page == page
assert workspace.title[0].value == "Multi-City Control Center"

demo_path = str(dashboard / "demo_app.py")
os.environ.pop("CITYMIND_OFFLINE_DEMO", None)
blocked = AppTest.from_file(demo_path, default_timeout=30).run()
assert not blocked.exception
assert blocked.error[0].value == "Offline demonstration is disabled."

os.environ["CITYMIND_OFFLINE_DEMO"] = "1"
demo = AppTest.from_file(demo_path, default_timeout=30).run()
try:
    assert not demo.exception and not demo.error
    demo.selectbox[0].set_value("barcelona")
    demo.button[0].click().run()
    assert not demo.exception and not demo.error
    demo.button[2].click().run()
    assert not demo.exception and not demo.error
    result = demo.session_state["citymind_demo_result"]
    cities = {city["city_id"]: city for city in result["cities"]}
    assert cities["barcelona"]["status"] == "success"
    assert cities["vienna"]["reason"] == "city_inactive"
    assert result["reserved_units"] == 2
    assert result["network_authorized"] is False
finally:
    if "citymind_isolated_demo" in demo.session_state:
        demo.session_state["citymind_isolated_demo"].close()
PY
