import { NextRequest, NextResponse } from "next/server";

// Acesso ao site protegido por senha (pedido do Bernardo, dez/2026).
// Para trocar a senha, defina SITE_PASSWORD nas variáveis de ambiente da Vercel
// (sem ela, vale a senha padrão abaixo). Para tirar a proteção, apague este arquivo.
const SENHA = process.env.SITE_PASSWORD || "terraventos";
const COOKIE = "ll_acesso";
const DIAS = 30;

async function token(senha: string) {
  const dados = new TextEncoder().encode("la-linea:" + senha);
  const hash = await crypto.subtle.digest("SHA-256", dados);
  return Array.from(new Uint8Array(hash)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function pagina(erro: boolean, destino: string) {
  const d = destino.replace(/[^\w\-./?=&#%]/g, "") || "/";
  return `<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>La Linea Exclusive · acesso</title>
<style>
@font-face{font-family:"Alta";src:url("/assets/fonts/Alta-Regular.woff2") format("woff2")}
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#EFE7DA;color:#142431;font-family:"Jost",system-ui,sans-serif;font-weight:300;padding:24px}
.c{width:100%;max-width:380px;text-align:center}
img{width:150px;height:auto;margin-bottom:28px}
h1{font-family:"Alta","Jost",sans-serif;font-weight:400;text-transform:uppercase;letter-spacing:.12em;font-size:26px;margin:0 0 8px}
p{margin:0 0 24px;font-size:15px;color:#5a5048}
input{width:100%;height:52px;border:1px solid #142431;border-radius:2px;background:#fff;padding:0 16px;font-size:16px;font-family:inherit;margin-bottom:12px}
button{width:100%;height:52px;border:0;border-radius:2px;background:#142431;color:#EFE7DA;font-size:13px;letter-spacing:.2em;text-transform:uppercase;cursor:pointer;font-family:inherit}
.e{color:#9b3d22;font-size:14px;margin:-4px 0 12px}
</style></head><body><form class="c" method="POST" action="/__acesso">
<img src="/assets/logo-terra-ventos.png" alt="Terra Ventos">
<h1>La Linea Exclusive</h1><p>Acesso reservado. Digite a senha para entrar.</p>
<input type="hidden" name="destino" value="${d}">
<input type="password" name="senha" placeholder="Senha" autocomplete="current-password" autofocus required>
${erro ? '<div class="e">Senha incorreta. Tente de novo.</div>' : ""}
<button type="submit">Entrar</button></form></body></html>`;
}

export async function proxy(req: NextRequest) {
  const { pathname, search } = req.nextUrl;
  const valido = await token(SENHA);

  if (pathname === "/__acesso" && req.method === "POST") {
    const form = await req.formData();
    const senha = String(form.get("senha") || "");
    const destino = String(form.get("destino") || "/");
    const seguro = destino.startsWith("/") && !destino.startsWith("//") ? destino : "/";
    if ((await token(senha)) !== valido) {
      return new NextResponse(pagina(true, seguro), { status: 401, headers: { "content-type": "text/html; charset=utf-8" } });
    }
    const res = NextResponse.redirect(new URL(seguro, req.url), 303);
    res.cookies.set(COOKIE, valido, { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: DIAS * 86400 });
    return res;
  }

  if (req.cookies.get(COOKIE)?.value === valido) return NextResponse.next();

  // Sem acesso: imagens, fontes e o logo da página de senha continuam liberados só para a tela de acesso
  if (pathname.startsWith("/assets/fonts/") || pathname === "/assets/logo-terra-ventos.png" || pathname === "/favicon.ico" || pathname === "/favicon.svg") {
    return NextResponse.next();
  }
  return new NextResponse(pagina(false, pathname + search), { status: 401, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}

export const config = { matcher: ["/((?!_next/).*)"] };
