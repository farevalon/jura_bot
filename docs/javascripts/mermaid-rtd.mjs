// SPDX-FileCopyrightText: 2026 The jura_bot contributors
// SPDX-License-Identifier: EUPL-1.2
//
// Renders Mermaid diagrams on the developer documentation (Read the Docs theme,
// ADR-0020). Material renders them itself on the public site. The Markdown
// fence produces <pre class="mermaid"><code>…</code></pre>; Mermaid needs the plain
// source in a block element, so each one is unwrapped before rendering.
// Version pinned; loaded only by the developer site.
import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.esm.min.mjs";

mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: "neutral" });

const blocks = document.querySelectorAll("pre.mermaid");
for (const pre of blocks) {
  const div = document.createElement("div");
  div.className = "mermaid";
  div.textContent = pre.textContent;
  pre.replaceWith(div);
}
if (blocks.length) {
  await mermaid.run({ querySelector: "div.mermaid" });
}
