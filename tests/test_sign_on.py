"""Who the sign-on says that is asking: the token has to be its own, for this program, and of today. No key and no database."""
import datetime
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from desk import sign_on

OURS, OTHER = (rsa.generate_private_key(public_exponent=65537, key_size=2048) for _ in range(2))


@pytest.fixture(scope="module")
def provider():
    """A sign-on that publishes its settings and its key, as OpenID Connect says."""
    class Published(BaseHTTPRequestHandler):
        def do_GET(self):
            issuer = f"http://127.0.0.1:{self.server.server_port}"
            body = json.dumps({"/.well-known/openid-configuration": {"issuer": issuer, "jwks_uri": f"{issuer}/keys"},
                               "/keys": {"keys": [{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(OURS.public_key())), "kid": "one", "use": "sig"}]}}[self.path]).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass
    web = ThreadingHTTPServer(("127.0.0.1", 0), Published)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{web.server_port}"
    web.shutdown()
    web.server_close()


@pytest.fixture
def token(provider):
    def make(key=OURS, algorithm="RS256", ago=0, kid="one", **said):
        now = datetime.datetime.now(datetime.UTC)
        all_ = {"iss": provider, "aud": "ontall", "sub": "marta", "name": "Marta Ríos", "iat": now - datetime.timedelta(hours=ago), "exp": now - datetime.timedelta(hours=ago) + datetime.timedelta(minutes=5), **said}
        return "Bearer " + jwt.encode({k: v for k, v in all_.items() if v is not None}, key, algorithm, headers={"kid": kid})
    return make


def test_who_it_is_comes_from_the_sign_on(provider, token):
    who = sign_on.SignOn(provider, "ontall").who
    assert who(token()) == ("marta", "Marta Ríos") and who(token(name=None)) == ("marta", "marta")
    assert who(token(ago=7)) == ("marta", "Marta Ríos")      # its five minutes were to come in: here it counts for a working day


def test_nobody_comes_in_with_a_token_that_is_not_theirs(provider, token):
    who = sign_on.SignOn(provider, "ontall").who
    unsigned = "Bearer " + jwt.encode({"iss": provider, "aud": "ontall", "sub": "marta", "iat": datetime.datetime.now(datetime.UTC)}, None, "none", headers={"kid": "one"})
    for wrong in (None, "", "Bearer ", "Bearer marta", "marta", token().replace("Bearer", "Basic"), token()[:-8] + "AAAAAAAA", unsigned,
                  token(OTHER), token(kid="another"), token("a secret of thirty two characters!!", "HS256"), token(aud="another-program"), token(iss="http://another"), token(ago=9), token(ago=-3), token(sub=None), token(iat=None)):
        assert who(wrong) is None, wrong


def test_a_sign_on_that_does_not_answer_is_not_a_no(token):
    with pytest.raises(sign_on.Closed):
        sign_on.SignOn("http://127.0.0.1:1", "ontall").who(token())


def test_the_sign_on_of_docker_compose_knows_the_invented_staff():
    """Each one comes in with their id, which is that of people.yaml: this is how the permissions find them."""
    from assistant import loading
    realm = json.loads((loading.FOLDER.parent / "sign-on" / "realm.json").read_text(encoding="utf-8"))
    named = {u["id"]: f"{u['firstName']} {u['lastName']}" for u in realm["users"]}
    staff = {id: p["name"] for company in loading.companies() for id, p in loading.read(company, "people").items()}
    assert {**staff, "jon": named["jon"]} == named and "jon" not in staff      # and somebody to whom nobody has given anything
    client, = realm["clients"]
    assert client["clientId"] == sign_on.CLIENT and sign_on.LOCAL.endswith(f"/realms/{realm['realm']}")
