"""FM-22 on an exported app: synthetic API fixtures, local browser faults, no providers.

Requires Playwright/Chrome and backend dev dependencies. Export with API URL http://patterns.test.
No production traffic or external email. Screenshots/raw fixture responses remain in ignored data.
"""

import argparse
import json
import mimetypes
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend/tests")]
from playwright.sync_api import sync_playwright
from test_checkin import TODAY, client, engine, make_team, signed_in


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--web", type=Path, required=True)
    web = parser.parse_args().web
    output = ROOT / "data/qa-fm22-browser"
    output.mkdir(parents=True, exist_ok=True)
    output.chmod(0o700)
    target = str(TODAY - timedelta(days=1))
    cases = (
        "network",
        "unavailable",
        "malformed_json",
        "missing_metrics",
        "wrong_date",
        "broken_later_metric",
    )
    expected_errors = {
        "network": "Could not reach the server.",
        "unavailable": "Service temporarily unavailable.",
        "malformed_json": "The server returned an unreadable response. Please try again.",
        "missing_metrics": "The server returned incomplete or incompatible daily figures. Please try again.",
        "broken_later_metric": "The server returned incomplete or incompatible daily figures. Please try again.",
        "wrong_date": "The server returned figures for a different requested date. Please try again.",
    }
    results = []
    with tempfile.TemporaryDirectory(prefix="patterns-fm22-") as scratch:
        bind = engine.__wrapped__(Path(scratch))
        api = client.__wrapped__(bind)
        team_id = make_team(bind)
        token = signed_in(api, bind, "boss@example.com")["Authorization"].split(" ", 1)[
            1
        ]
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            for theme in ("light", "dark"):
                for fault in cases:
                    active, faults, requests = {"enabled": False}, [], []
                    context = browser.new_context(color_scheme=theme)
                    context.add_init_script(
                        "localStorage.setItem('patterns.session',"
                        + json.dumps(token)
                        + ");"
                        "let h=0; for(const c of 'boss@example.com') h=(h*31+c.charCodeAt(0))>>>0;"
                        "localStorage.setItem('patterns.tour.'+h.toString(36),'1');"
                    )
                    page = context.new_page()
                    page.set_default_timeout(20000)
                    page.clock.install()
                    errors = []
                    console_errors = []
                    page.on(
                        "pageerror",
                        lambda error, captured=errors: captured.append(str(error)),
                    )

                    page.on(
                        "console",
                        lambda message, captured=console_errors: (
                            captured.append(message.type)
                            if message.type == "error"
                            else None
                        ),
                    )

                    def local_api(
                        route,
                        _request=None,
                        *,
                        active=active,
                        faults=faults,
                        requests=requests,
                        fault=fault,
                    ):
                        request = route.request
                        url = urlsplit(request.url)
                        path = url.path + ("?" + url.query if url.query else "")
                        selected = url.path.endswith("/daily-metrics") and parse_qs(
                            url.query
                        ).get("day") == [target]
                        if selected:
                            requests.append(target)
                        inject = active["enabled"] and selected
                        if inject:
                            faults.append(fault)
                            if fault == "network":
                                route.abort("connectionfailed")
                                return
                            if fault == "unavailable":
                                route.fulfill(
                                    status=503,
                                    json={
                                        "error": {
                                            "code": "unavailable",
                                            "message": "Service temporarily unavailable.",
                                        }
                                    },
                                )
                                return
                            if fault == "malformed_json":
                                route.fulfill(
                                    status=200,
                                    body="{",
                                    content_type="application/json",
                                )
                                return
                            if fault == "wrong_date":
                                path = (
                                    url.path + "?day=" + str(TODAY - timedelta(days=2))
                                )
                        headers = {
                            k: v
                            for k, v in request.headers.items()
                            if k.lower() not in ("host", "content-length", "connection")
                        }
                        response = api.request(
                            request.method,
                            path,
                            headers=headers,
                            content=request.post_data_buffer,
                        )
                        if inject:
                            body = response.json()
                            if fault == "missing_metrics":
                                body.pop("metrics")
                            if fault == "broken_later_metric":
                                body["metrics"][-1]["evidence"] = None
                            route.fulfill(status=200, json=body)
                        else:
                            route.fulfill(
                                status=response.status_code,
                                body=response.content,
                                content_type=response.headers.get(
                                    "content-type", "application/json"
                                ),
                            )

                    def static(route):
                        path = web / urlsplit(route.request.url).path.lstrip("/")
                        if route.request.resource_type == "document":
                            path = web / "index.html"
                        route.fulfill(
                            path=str(path),
                            content_type=mimetypes.guess_type(path)[0]
                            or "application/octet-stream",
                        )

                    page.route("http://patterns.test/**", local_api)
                    page.route("http://preview.test/**", static)
                    page.goto(f"http://preview.test/team-metrics?team={team_id}")
                    page.get_by_text(
                        "Daily figures, including today", exact=True
                    ).click()
                    page.get_by_placeholder("YYYY-MM-DD").fill(target)
                    page.get_by_text("Go to date", exact=True).click()
                    page.get_by_text(
                        "Daily team figures · " + target, exact=True
                    ).wait_for()
                    active["enabled"] = True
                    # Expire the app's one-minute cache before the focus-triggered refetch.
                    page.clock.fast_forward(61_000)
                    page.evaluate(
                        "Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});"
                        "window.dispatchEvent(new Event('visibilitychange'));"
                        "Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});"
                        "window.dispatchEvent(new Event('visibilitychange'));"
                        "delete document.visibilityState;"
                    )
                    page.get_by_text("Could not load this", exact=True).wait_for()
                    assert faults
                    page.get_by_text(expected_errors[fault], exact=True).wait_for()
                    assert (
                        page.get_by_text(
                            "Daily team figures · " + target, exact=True
                        ).count()
                        == 0
                    )
                    assert page.get_by_placeholder("YYYY-MM-DD").count() == 0
                    page.screenshot(
                        path=str(output / f"{theme}-{fault}-error.png"), full_page=True
                    )
                    active["enabled"] = False
                    before = len(requests)
                    page.get_by_text("Try again", exact=True).click()
                    page.get_by_text(
                        "Daily team figures · " + target, exact=True
                    ).wait_for()
                    assert len(requests) > before
                    assert page.get_by_placeholder("YYYY-MM-DD").input_value() == target
                    assert not errors, errors
                    page.screenshot(
                        path=str(output / f"{theme}-{fault}-recovered.png"),
                        full_page=True,
                    )
                    results.append(
                        {
                            "theme": theme,
                            "fault": fault,
                            "pass": True,
                            "cached_figure_hidden": True,
                            "selected_date_retained": True,
                            "retry_uses_backend": True,
                            "expected_error_matched": True,
                            "javascript_errors": len(errors),
                            "console_error_events": len(console_errors),
                            "injected_failed_requests": len(faults),
                        }
                    )
                    context.close()
            browser.close()
        api.close()
        bind.dispose()
    (output / "summary.json").write_text(
        json.dumps({"provenance": "fully_generated", "cases": results}, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "passed": len(results),
                "cases": len(cases) * 2,
                "provenance": "fully_generated",
            }
        )
    )


if __name__ == "__main__":
    main()
