/* Render the Mermaid diagrams on the documentation site.
 *
 * Every diagram is written as a ```mermaid fence, so GitHub renders it without help and
 * `pymdownx.superfences` turns it into <pre class="sdga-mermaid"><code>…</code></pre> here. The
 * class is deliberately not `mermaid`: Material's own loader fetches Mermaid from a CDN when it
 * sees that name, and this site loads its assets from its own origin only.
 *
 * `mermaid.render()` is called per block rather than `mermaid.run()`, because `run()` reads a
 * <pre> as markup and the code fence nests a <code> element inside it. The source is kept on the
 * block so a second draw (theme change, instant navigation) starts from the text again.
 *
 * Two things are redrawn rather than drawn once: the theme toggle bakes colours into the SVG, and
 * instant navigation swaps the page body under a script that already ran.
 */
(function () {
  "use strict";

  var SELECTOR = "pre.sdga-mermaid";
  var counter = 0;
  var observer = null;

  function scheme() {
    var body = document.body;
    var value = body ? body.getAttribute("data-md-color-scheme") : null;
    return value === "slate" ? "dark" : "default";
  }

  function config() {
    var dark = scheme() === "dark";
    return {
      startOnLoad: false,
      securityLevel: "strict",
      theme: dark ? "dark" : "default",
      fontFamily: "inherit",
      themeVariables: {
        fontSize: "14px",
        primaryColor: dark ? "#151c21" : "#fbfaf7",
        primaryTextColor: dark ? "#edf1f4" : "#1b1f23",
        primaryBorderColor: dark ? "#27333c" : "#e0ded8",
        lineColor: dark ? "#a8b6c1" : "#4e5b66",
        secondaryColor: dark ? "#1b242b" : "#f2ece2",
        tertiaryColor: dark ? "#11181d" : "#f6f4ef"
      },
      flowchart: { curve: "basis", htmlLabels: true, useMaxWidth: true },
      sequence: { useMaxWidth: true },
      er: { useMaxWidth: true }
    };
  }

  function source(block) {
    var code = block.querySelector("code");
    return (code ? code.textContent : block.textContent).trim();
  }

  function draw(block) {
    var text = block.dataset.sdgaSource;
    var id = "sdga-mermaid-" + (counter += 1);
    var result;
    try {
      result = window.mermaid.render(id, text);
    } catch (error) {
      return false;
    }
    return Promise.resolve(result).then(
      function (out) {
        block.innerHTML = out.svg;
        block.setAttribute("data-processed", "true");
        if (typeof out.bindFunctions === "function") out.bindFunctions(block);
        return true;
      },
      function () {
        // A syntax error keeps the source visible rather than an empty panel. The build cannot
        // see this, so the text is the fallback a reader gets.
        block.textContent = text;
        return false;
      }
    );
  }

  function redraw() {
    if (!window.mermaid) return;
    var found = Array.prototype.slice.call(document.querySelectorAll(SELECTOR));
    if (!found.length) return;
    found.forEach(function (block) {
      if (typeof block.dataset.sdgaSource !== "string") {
        block.dataset.sdgaSource = source(block);
      }
    });
    window.mermaid.initialize(config());
    found.reduce(function (chain, block) {
      return chain.then(function () {
        return draw(block);
      });
    }, Promise.resolve());
  }

  function watchScheme() {
    if (observer) observer.disconnect();
    if (!document.body) return;
    var current = scheme();
    observer = new MutationObserver(function () {
      if (scheme() === current) return;
      current = scheme();
      redraw();
    });
    observer.observe(document.body, { attributes: true, attributeFilter: ["data-md-color-scheme"] });
  }

  function start() {
    watchScheme();
    redraw();
  }

  if (window.document$ && typeof window.document$.subscribe === "function") {
    // Material's observable fires on the first load and after every instant navigation.
    window.document$.subscribe(start);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
