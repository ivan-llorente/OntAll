"""Who is asking. The company's sign-on says it, with a signed token that the web brings: nobody has a password here, and there is no list of people to pick from.
The token is checked here in every call, so what the web shows, or what somebody writes by hand, opens nothing."""
import datetime
import json
import os
import urllib.request

import jwt

LOCAL = "http://localhost:8081/realms/ontall"      # the sign-on of docker-compose.yml, with the invented staff
CLIENT = "ontall"
DAY = datetime.timedelta(hours=8)     # a working day: after it, the sign-on is asked again
SIGNED = ["RS256", "PS256", "ES256"]      # never with a secret that the web also has


class Closed(Exception):
    """The sign-on does not answer, so it cannot be known who is there."""


class SignOn:
    def __init__(self, issuer=None, client=None, keys=None):
        self.issuer, self.client = issuer or os.environ.get("SIGN_ON_ISSUER") or LOCAL, client or os.environ.get("SIGN_ON_CLIENT_ID") or CLIENT
        self.keys = keys     # who gives the key of a token. Without it, those that the sign-on publishes

    def published(self):
        """The keys of the sign-on. They are asked for once, and again when a token comes with one that is not known."""
        if not self.keys:
            with urllib.request.urlopen(f"{self.issuer.rstrip('/')}/.well-known/openid-configuration", timeout=5) as answer:
                settings = json.load(answer)
            if settings.get("issuer") != self.issuer:
                raise Closed(f"The sign-on at {self.issuer} says that it is {settings.get('issuer')}")
            self.keys = jwt.PyJWKClient(settings["jwks_uri"], timeout=5)
        return self.keys

    def who(self, header):
        """The id and the name of whoever asks, from the header Authorization, or None if nobody has signed in or the working day is over."""
        kind, _, token = (header or "").partition(" ")
        if kind != "Bearer" or not token:
            return None
        try:
            said = jwt.decode(token, self.published().get_signing_key_from_jwt(token).key, algorithms=SIGNED, audience=self.client, issuer=self.issuer,
                              leeway=60, options={"require": ["sub", "iat"], "verify_exp": False})      # it says who came in, and for how long is decided here
        except (jwt.PyJWKClientConnectionError, OSError, ValueError) as error:      # OSError: also a time that is over
            raise Closed(f"The sign-on does not answer at {self.issuer}") from error
        except jwt.PyJWTError:
            return None
        began = datetime.datetime.fromtimestamp(said["iat"], datetime.UTC)
        if datetime.datetime.now(datetime.UTC) - began > DAY:
            return None
        return said["sub"], said.get("name") or said["sub"]
