"""JSON-over-stdin client for a local ApplyWise server."""

import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

BASE_URL = "http://127.0.0.1:8000/api"


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def call_applywise(command):
    if not isinstance(command, dict) or not isinstance(command.get("action"), str):
        raise ValueError("Supply a JSON object with an action.")

    action = command["action"]
    routes = {
        "overview": ("GET", "/overview"),
        "list": ("GET", "/applications"),
        "match": ("POST", "/match"),
        "create": ("POST", "/applications"),
        "update": ("PATCH", "/applications"),
    }
    if action not in routes:
        raise ValueError("Unknown action. Use overview, list, match, create or update.")
    method, path = routes[action]

    if action == "update":
        application_id = command.get("id")
        if type(application_id) is not int or application_id < 1:
            raise ValueError("Update requires a positive integer application ID.")
        path += f"/{application_id}"
    if action == "list":
        query = command.get("query", {})
        if not isinstance(query, dict) or query.keys() - {"q", "status"}:
            raise ValueError("List query accepts only q and status.")
        if query:
            path += "?" + urlencode(query)

    body = None
    if method != "GET":
        data = command.get("data")
        if not isinstance(data, dict):
            raise ValueError("This action requires a data object.")
        body = json.dumps(data).encode("utf-8")

    request = Request(
        BASE_URL + path, data=body, method=method, headers={"Content-Type": "application/json"}
    )
    opener = build_opener(ProxyHandler({}), RejectRedirects())
    with opener.open(request, timeout=10) as response:
        return json.load(response)


def main():
    try:
        result = call_applywise(json.load(sys.stdin))
    except HTTPError as exc:
        result = {"error": "ApplyWise rejected the request.", "status": exc.code}
    except (URLError, TimeoutError):
        result = {"error": "ApplyWise did not respond. Check the local server and verify any pending write."}
    except json.JSONDecodeError:
        result = {"error": "Expected a valid JSON request or response."}
    except ValueError as exc:
        result = {"error": str(exc)}
    print(json.dumps(result))
    return int(isinstance(result, dict) and "error" in result)


if __name__ == "__main__":
    sys.exit(main())
