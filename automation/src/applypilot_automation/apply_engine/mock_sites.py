"""Local mock ATS application server (Greenhouse, Lever, Generic HTML, CAPTCHA/OTP blocks) for safe testing."""

from contextlib import contextmanager
from email.parser import BytesParser
from email.policy import default as email_default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from typing import Any, Iterator

_GREENHOUSE_HTML = """<!doctype html>
<html>
<head><title>Greenhouse Application - VectorAI</title></head>
<body>
  <h1>AI/ML Engineering Intern — VectorAI</h1>
  <form id="application_form" data-platform="greenhouse" method="post" action="/greenhouse/submit" enctype="multipart/form-data">
    <div><label for="first_name">First Name</label><input id="first_name" name="first_name" type="text" required /></div>
    <div><label for="last_name">Last Name</label><input id="last_name" name="last_name" type="text" required /></div>
    <div><label for="email">Email</label><input id="email" name="email" type="email" required /></div>
    <div><label for="phone">Phone</label><input id="phone" name="phone" type="tel" required /></div>
    <div><label for="linkedin">LinkedIn Profile</label><input id="linkedin" name="linkedin" type="url" /></div>
    <div>
      <label for="degree">Degree</label>
      <select id="degree" name="degree" required>
        <option value="">Select degree...</option>
        <option value="btech">B.Tech</option>
        <option value="mtech">M.Tech</option>
        <option value="phd">PhD</option>
      </select>
    </div>
    <div>
      <label for="q_python">Explain your experience with Python.</label>
      <textarea id="q_python" name="q_python" required></textarea>
    </div>
    <div><label for="resume">Resume / CV</label><input id="resume" name="resume" type="file" required /></div>
    <div><label><input id="accuracy_chk" name="accuracy_chk" type="checkbox" required /> I certify that all information is accurate.</label></div>
    <button id="submit_app" type="submit">Submit Application</button>
  </form>
</body>
</html>"""

_LEVER_HTML = """<!doctype html>
<html>
<head><title>Lever Application - StreamGrid</title></head>
<body>
  <h1>Data Engineering Intern — StreamGrid</h1>
  <form class="application-form" data-platform="lever" method="post" action="/lever/submit" enctype="multipart/form-data">
    <div><label for="name">Full Name</label><input id="name" name="name" type="text" required /></div>
    <div><label for="email">Email</label><input id="email" name="email" type="email" required /></div>
    <div><label for="phone">Phone</label><input id="phone" name="phone" type="tel" /></div>
    <div><label for="github">GitHub URL</label><input id="github" name="github" type="url" /></div>
    <div>
      <label for="q_project">Describe a relevant project.</label>
      <textarea id="q_project" name="q_project" required></textarea>
    </div>
    <div><label for="resume">Upload Resume</label><input id="resume" name="resume" type="file" required /></div>
    <button class="application-submit" type="submit">Submit Application</button>
  </form>
</body>
</html>"""

_GENERIC_HTML = """<!doctype html>
<html>
<head><title>Careers Application Form</title></head>
<body>
  <h1>Software Engineer Application</h1>
  <form id="career_form" method="post" action="/generic/submit" enctype="multipart/form-data">
    <div><label for="full_name">Full Name</label><input id="full_name" name="full_name" type="text" required /></div>
    <div><label for="email">Email Address</label><input id="email" name="email" type="email" required /></div>
    <div>
      <label>Work Authorization</label>
      <label><input type="radio" name="work_auth" value="Authorized" required /> Authorized</label>
      <label><input type="radio" name="work_auth" value="Requires Visa" required /> Requires Visa</label>
    </div>
    <div>
      <label for="salary_q">What is your expected salary?</label>
      <input id="salary_q" name="salary_q" type="text" required />
    </div>
    <div><label for="resume_file">Resume PDF</label><input id="resume_file" name="resume_file" type="file" required /></div>
    <button type="submit">Apply Now</button>
  </form>
</body>
</html>"""

_CAPTCHA_HTML = """<!doctype html>
<html>
<head><title>Security Check</title></head>
<body>
  <h1>Human Verification</h1>
  <div class="g-recaptcha" data-sitekey="mock-site-key">Please verify you are not a robot (CAPTCHA)</div>
  <form method="post" action="/greenhouse/submit">
    <input name="email" type="email" required />
    <button type="submit">Submit</button>
  </form>
</body>
</html>"""

_OTP_HTML = """<!doctype html>
<html>
<head><title>Two-Factor Verification</title></head>
<body>
  <h1>Enter OTP Verification Code</h1>
  <p>Please enter the one-time password sent to your email to continue.</p>
  <form method="post" action="/greenhouse/submit">
    <input name="otp" type="text" required />
    <button type="submit">Verify Code</button>
  </form>
</body>
</html>"""


class MockATSServer:
    """Thread-safe local mock ATS server tracking submitted payloads in memory."""

    def __init__(self) -> None:
        self.submissions: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                routes = {
                    "/greenhouse/apply": _GREENHOUSE_HTML,
                    "/lever/apply": _LEVER_HTML,
                    "/generic/apply": _GENERIC_HTML,
                    "/blocked/captcha": _CAPTCHA_HTML,
                    "/blocked/otp": _OTP_HTML,
                }
                html = routes.get(self.path)
                if html is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length)
                ctype = self.headers.get("Content-Type", "")
                parsed_fields: dict[str, Any] = {}
                uploaded_files: list[str] = []

                if "multipart/form-data" in ctype:
                    msg = BytesParser(policy=email_default).parsebytes(
                        f"Content-Type: {ctype}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw
                    )
                    if msg.is_multipart():
                        for part in msg.iter_parts():
                            name = part.get_param("name", header="content-disposition")
                            fname = part.get_filename()
                            if fname:
                                uploaded_files.append(fname)
                            elif name:
                                payload = part.get_payload(decode=True) or b""
                                parsed_fields[name] = payload.decode("utf-8", errors="ignore")

                if not uploaded_files or not (parsed_fields.get("email") or "").strip():
                    err_html = (
                        "<!doctype html><html><body>"
                        "<div class='field-error'>Validation failed: email and resume file are required.</div>"
                        "</body></html>"
                    ).encode("utf-8")
                    self.send_response(400)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(err_html)))
                    self.end_headers()
                    self.wfile.write(err_html)
                    return

                with server_ref._lock:
                    server_ref.submissions.append(
                        {
                            "path": self.path,
                            "fields": parsed_fields,
                            "files": uploaded_files,
                        }
                    )

                conf_html = (
                    "<!doctype html><html><body>"
                    "<div class='confirmation-banner' data-application-confirmed='true'>"
                    "Application submitted — Thank you for applying!"
                    "</div></body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(conf_html)))
                self.end_headers()
                self.wfile.write(conf_html)

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


@contextmanager
def run_mock_ats_server() -> Iterator[MockATSServer]:
    srv = MockATSServer()
    srv.start()
    try:
        yield srv
    finally:
        srv.stop()
