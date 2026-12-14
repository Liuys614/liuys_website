export async function onRequest(context) {
  const { request, env } = context;
  if (request.method !== "GET" && request.method !== "HEAD") {
    return context.next();
  }

  const url = new URL(request.url);
  const { pathname } = url;

  if (!pathname.endsWith(".html")) {
    return context.next();
  }

  // Preserve exact .html URLs with HTTP 200 instead of Cloudflare Pages' default 308 pretty-URL redirect.
  const rewrittenPath = pathname.endsWith("/index.html")
    ? pathname.slice(0, -10)
    : pathname.slice(0, -5);

  const assetUrl = new URL(rewrittenPath + url.search, url.origin);
  return env.ASSETS.fetch(new Request(assetUrl.toString(), request));
}
