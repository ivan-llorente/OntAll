// The company's sign-on, with OpenID Connect. Nobody has a password of OntAll: it sends each person there and reads who comes back.
import * as oidc from "openid-client";

const HERE = { issuer: "http://localhost:8081/realms/ontall", id: "ontall", secret: "only-for-your-computer" };      // the one of docker-compose.yml, with the invented staff
const ASKS = ["login_required", "interaction_required", "consent_required", "account_selection_required"];      // what it says when it was asked to show nothing, and cannot

const WAITS = 5;      // seconds for it to answer. After them, whoever waits is told

/** The sign-on does not answer, or it is not set as it should: now nobody can come in */
export class Closed extends Error {}
/** What has to be remembered until the person is back */
export type Going = { state: string; nonce: string; verifier: string };

function settings() {
  const { SIGN_ON_ISSUER: issuer, SIGN_ON_CLIENT_ID: id = HERE.id, SIGN_ON_CLIENT_SECRET: secret } = process.env;
  if (!issuer) return HERE;
  if (!secret) throw new Closed("SIGN_ON_CLIENT_SECRET is not set");
  return { issuer, id, secret };
}

async function service() {
  const { issuer, id, secret } = settings(), url = new URL(issuer), near = url.protocol === "http:" && ["localhost", "127.0.0.1"].includes(url.hostname);
  try { return await oidc.discovery(url, id, secret, undefined, { timeout: WAITS, ...(near && { execute: [oidc.allowInsecureRequests] }) }); }
  catch (cause) { throw new Closed(`The sign-on does not answer at ${issuer}`, { cause }); }
}

/** Where to send somebody to sign in. `quietly`: it shows nothing, and only says who has already signed in with this browser, in this product or in another */
export async function go(back: URL, quietly: boolean): Promise<{ to: URL; going: Going }> {
  const config = await service(), going = { state: oidc.randomState(), nonce: oidc.randomNonce(), verifier: oidc.randomPKCECodeVerifier() };
  const to = oidc.buildAuthorizationUrl(config, {
    redirect_uri: back.href, scope: "openid profile", state: going.state, nonce: going.nonce, code_challenge: await oidc.calculatePKCECodeChallenge(going.verifier), code_challenge_method: "S256", ...(quietly && { prompt: "none" }) });
  return { to, going };
}

/** Who has come back: the signed token that names them. Or "ask": it cannot be known without asking them; "no": the company does not let them in; "again": it was not finished */
export async function come(at: URL, { state, nonce, verifier }: Going): Promise<{ token: string } | "ask" | "no" | "again"> {
  const config = await service();
  try {
    const { id_token } = await oidc.authorizationCodeGrant(config, at, { pkceCodeVerifier: verifier, expectedState: state, expectedNonce: nonce, idTokenExpected: true });
    return { token: id_token! };
  } catch (e) {
    if (e instanceof oidc.AuthorizationResponseError) return ASKS.includes(e.error) ? "ask" : e.error === "access_denied" ? "no" : "again";
    const status = e instanceof oidc.ResponseBodyError ? e.status : (e as Error).cause instanceof Response ? ((e as Error).cause as Response).status : 0;
    if (e instanceof TypeError || status >= 500 || (e as { code?: string }).code === "OAUTH_TIMEOUT") throw new Closed("The sign-on did not say who has come back", { cause: e });
    if (e instanceof oidc.ResponseBodyError || e instanceof oidc.ClientError) return "again";
    throw e;
  }
}

/** Where the sign-on forgets whoever has signed in with this browser, or nothing if it has no such place */
export async function leave(back: URL, token?: string): Promise<URL | null> {
  const config = await service();
  return config.serverMetadata().end_session_endpoint ? oidc.buildEndSessionUrl(config, { post_logout_redirect_uri: back.href, ...(token && { id_token_hint: token }) }) : null;
}
