"""Local same-origin gateway. Static pages and the JSON service are independent WSGI apps."""
from pathlib import Path
import re
from werkzeug.utils import send_file, safe_join
from werkzeug.wrappers import Response

ROOT = Path(__file__).resolve().parent / "frontend"
PAGES = {
    "/":"entry", "/login":"entry", "/register":"register", "/logout":"logout",
    "/admin":"admin", "/hr":"hr", "/candidate":"candidate", "/employee":"employee",
    "/create_test":"create_test", "/edit_test":"edit_test",
    "/maps":"maps", "/create_map":"map-editor", "/hr/report_editor":"report_editor",
    "/hr/compare_candidates":"compare_candidates",
}
DETAILS={"edit_map":"map-editor","view_map":"view-map","take_test":"take_test",
         "test_result":"test_result","hr/test_results":"hr_test_result","reports":"view_report"}

def page(path):
    if path in PAGES:return PAGES[path]+".html"
    match=re.fullmatch(r"/([\w/]+)/[0-9]+",path)
    if match and match[1] in DETAILS:return DETAILS[match[1]]+".html"

def frontend(environ,start_response):
    path=environ['PATH_INFO']
    asset=path.startswith('/static/')
    filename=safe_join(str(ROOT),path[1:] if asset else page(path) or '')
    if not filename or not Path(filename).is_file():
        return Response("Not found",404)(environ,start_response)
    response=send_file(filename,environ,conditional=True)
    response.headers["Cache-Control"]="no-cache"
    return response(environ,start_response)

def gateway(api):
    def handle(environ,start_response):
        path=environ['PATH_INFO']
        if environ['REQUEST_METHOD'] in ('GET','HEAD') and (page(path) or path.startswith('/static/')):
            return frontend(environ,start_response)
        return api(environ,start_response)
    return handle
