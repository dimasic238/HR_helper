"""Binary content is transported as a JSON value, including downloads."""

from base64 import b64encode
from flask import jsonify


def attachment(content, mime, filename):
    if hasattr(content, "getvalue"):
        content = content.getvalue()
    if isinstance(content, str):
        content = content.encode()
    return jsonify(
        file=dict(name=filename, mime=mime, base64=b64encode(content or b"").decode())
    )
