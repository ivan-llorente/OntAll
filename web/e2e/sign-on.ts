// A company's sign-on for these tests, as small as it can be: it says who somebody is by the cookie `who`, and asks for it if there is none.
// It is also the other web of the portal, for signing out and for going from one product to another: it has Home, Work and its epics, and what the box of the bar finds, and Team knowledge does not answer. Usage: node e2e/sign-on.ts <port> <address of the web>
import { createHash, createSign, generateKeyPairSync, randomUUID } from "node:crypto";
import { createServer, type ServerResponse } from "node:http";

const [port, web] = process.argv.slice(2), HERE = `http://localhost:${port}`, { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
const codes = new Map<string, { who: string; nonce?: string; challenge: string }>(), coded = (x: object) => Buffer.from(JSON.stringify(x)).toString("base64url");
const NAMES: Record<string, string> = { jon: "Jon Arana" };      // the others have theirs in OntAll

function token(who: string, nonce?: string) {
  const now = Math.floor(Date.now() / 1000), said = `${coded({ alg: "RS256", kid: "one" })}.${coded({ iss: HERE, aud: "ontall", sub: who, name: NAMES[who] ?? who, iat: now, exp: now + 300, nonce })}`;
  return `${said}.${createSign("RSA-SHA256").update(said).sign(privateKey, "base64url")}`;
}
const json = (r: ServerResponse, status: number, body: object) => r.writeHead(status, { "Content-Type": "application/json" }).end(JSON.stringify(body));
const go = (r: ServerResponse, to: string, cookie?: string) => r.writeHead(302, { Location: to, ...(cookie && { "Set-Cookie": cookie }) }).end();

createServer(async (request, r) => {
  const { pathname, searchParams: q } = new URL(request.url!, HERE), who = /(?:^|; )who=(\w+)/.exec(request.headers.cookie ?? "")?.[1];
  let body = ""; for await (const part of request) body += part;
  if (pathname === "/.well-known/openid-configuration") return json(r, 200, {
    issuer: HERE, authorization_endpoint: `${HERE}/authorize`, token_endpoint: `${HERE}/token`, jwks_uri: `${HERE}/keys`, end_session_endpoint: `${HERE}/end`,
    response_types_supported: ["code"], subject_types_supported: ["public"], id_token_signing_alg_values_supported: ["RS256"] });
  if (pathname === "/keys") return json(r, 200, { keys: [{ ...publicKey.export({ format: "jwk" }), kid: "one", use: "sig", alg: "RS256" }] });
  if (pathname === "/authorize") {
    const back = new URL(q.get("redirect_uri")!), named = q.get("who"); back.searchParams.set("state", q.get("state")!);
    if (named) return go(r, `/authorize?${(q.delete("who"), q)}`, `who=${named}; Path=/`);
    if (who === "nobody") back.searchParams.set("error", "access_denied");      // somebody whom the company does not let in
    else if (who) { const code = randomUUID(); codes.set(code, { who, nonce: q.get("nonce") ?? undefined, challenge: q.get("code_challenge")! }); back.searchParams.set("code", code); }
    else if (q.get("prompt") === "none") back.searchParams.set("error", "login_required");
    else return r.writeHead(200, { "Content-Type": "text/html" }).end(`<!doctype html><link rel="icon" href="data:,"><title>The company</title><h1>The company</h1><form>${[...q].map(([k, v]) => `<input type="hidden" name="${k}" value="${v}">`).join("")}<label>Name <input name="who"></label><button>Go on</button></form>`);
    return go(r, back.href);
  }
  if (pathname === "/token") {
    const given = new URLSearchParams(body), code = codes.get(given.get("code")!); codes.delete(given.get("code")!);
    if (!code || createHash("sha256").update(given.get("code_verifier")!).digest("base64url") !== code.challenge) return json(r, 400, { error: "invalid_grant" });
    return json(r, 200, { access_token: "x", token_type: "Bearer", expires_in: 300, id_token: token(code.who, code.nonce) });
  }
  if (pathname === "/end") return go(r, q.get("post_logout_redirect_uri")!, "who=; Path=/; Max-Age=0");
  if (pathname === "/sign-out/next") return go(r, `${web}/sign-out/end`, "work=forgotten; Path=/");      // the other web
  if (pathname === "/" || pathname === "/work") return r.writeHead(200, { "Content-Type": "text/html" }).end(`<!doctype html><link rel="icon" href="data:,"><h1>${pathname === "/" ? "Home" : "Work"}</h1>`);
  if (pathname === "/find") return r.writeHead(200, { "Content-Type": "text/html" }).end(`<!doctype html><link rel="icon" href="data:,"><h1>Everything called ${encodeURIComponent(q.get("q") ?? "")}</h1>`);
  if (pathname.startsWith("/epics/")) return r.writeHead(200, { "Content-Type": "text/html" }).end(`<!doctype html><link rel="icon" href="data:,"><h1>${pathname.split("/")[2]}</h1>`);
  if (pathname.startsWith("/as/")) return r.end(token(pathname.slice(4)));      // for the tests that ask Python without a browser
  json(r, 404, {});
}).listen(Number(port), "127.0.0.1");
