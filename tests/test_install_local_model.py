import hashlib
import io
import json
import sys
import tarfile
from urllib.error import HTTPError

import pytest

from simulation import install_local_model as installer


@pytest.mark.parametrize("reject_first_license_request", [False, True])
def test_installer_uses_a_fresh_token_for_each_asset(monkeypatch, tmp_path, reject_first_license_request):
    weights = b"fixture weights"
    license_text = b"fixture license"
    weights_digest = hashlib.sha256(weights).hexdigest()
    license_digest = hashlib.sha256(license_text).hexdigest()
    monkeypatch.setattr(installer, "MODEL_DIGEST", weights_digest)
    monkeypatch.setattr(installer, "LICENSE_DIGEST", license_digest)

    archive = tmp_path / installer.RUNTIME
    with tarfile.open(archive, "w:gz"):
        pass
    monkeypatch.setattr(installer, "RUNTIME_DIGEST", installer.sha256(archive))
    monkeypatch.setattr(sys, "argv", ["install_local_model", "--directory", str(tmp_path)])

    issued_tokens = []
    blob_requests = []

    def open_url(request, timeout):
        if isinstance(request, str):
            assert request.startswith("https://auth.docker.io/token?")
            token = f"token-{len(issued_tokens) + 1}"
            issued_tokens.append(token)
            return io.BytesIO(json.dumps({"token": token}).encode())
        digest = request.full_url.rsplit(":", 1)[1]
        token = request.get_header("Authorization")
        blob_requests.append((digest, token))
        if digest == weights_digest:
            return io.BytesIO(weights)
        assert digest == license_digest
        if token == "Bearer token-1" or (reject_first_license_request and token == "Bearer token-2"):
            raise HTTPError(request.full_url, 401, "Expired", {}, None)
        return io.BytesIO(license_text)

    monkeypatch.setattr(installer, "urlopen", open_url)
    installer.main()
    assert (tmp_path / installer.MODEL).read_bytes() == weights
    assert (tmp_path / "Qwen3-LICENSE.txt").read_bytes() == license_text
    expected = [(weights_digest, "Bearer token-1"), (license_digest, "Bearer token-2")]
    if reject_first_license_request:
        expected.append((license_digest, "Bearer token-3"))
    assert blob_requests == expected
