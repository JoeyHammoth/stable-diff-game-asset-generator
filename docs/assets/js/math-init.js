/* Render LaTeX math on the documentation site.
 *
 * `pymdownx.arithmatex` (generic mode) turns `$...$` and `$$...$$` into
 * `<span class="arithmatex">\(…\)</span>` and `<div class="arithmatex">\[…\]</div>`.
 * KaTeX is vendored under assets/katex so the site never asks a third-party CDN
 * for fonts or scripts (the same rule the Mermaid runtime follows).
 *
 * `renderMathInElement` walks the text nodes of the page and renders every
 * `\(…\)` / `\[…\]` pair. It ignores code blocks, so a shell example that starts
 * a line with `$` stays code. Material's `document$` fires once per page and
 * after every instant navigation, when the replaced body must be rendered again.
 */
(function () {
  "use strict";

  var OPTIONS = {
    delimiters: [
      { left: "\\[", right: "\\]", display: true },
      { left: "\\(", right: "\\)", display: false }
    ],
    ignoredTags: ["script", "noscript", "style", "textarea", "pre", "code", "option"],
    throwOnError: false
  };

  function render() {
    if (!window.renderMathInElement || !document.body) return;
    window.renderMathInElement(document.body, OPTIONS);
  }

  if (window.document$ && typeof window.document$.subscribe === "function") {
    window.document$.subscribe(render);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", render);
  } else {
    render();
  }
})();
