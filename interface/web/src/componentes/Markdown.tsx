// Markdown mínimo dos relatórios de pesquisa e da ficha de estilo: títulos, listas, negrito e links.
const esc = (t: string) =>
  t.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);

function inline(t: string): string {
  return esc(t)
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
}

export function paraHtml(texto: string): string {
  const out: string[] = [];
  let lista = false;
  for (const linha of String(texto || "").split("\n")) {
    const h = linha.match(/^(#{1,6})\s+(.*)/);
    const li = linha.match(/^\s*(?:[-*]|\d+[.)])\s+(.*)/);
    if (li) {
      if (!lista) { out.push("<ul>"); lista = true; }
      out.push(`<li>${inline(li[1]!)}</li>`);
      continue;
    }
    if (lista) { out.push("</ul>"); lista = false; }
    if (h) out.push(`<h4>${inline(h[2]!)}</h4>`);
    else if (linha.trim()) out.push(`<p>${inline(linha)}</p>`);
  }
  if (lista) out.push("</ul>");
  return out.join("");
}

export function Markdown({ texto, className = "" }: { texto: string; className?: string }) {
  return <div className={`md ${className}`} dangerouslySetInnerHTML={{ __html: paraHtml(texto) }} />;
}
