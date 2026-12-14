/* Render the Mermaid diagrams on the documentation site.
 *
 * Every diagram is written as a ```mermaid fence, so GitHub renders it without help and
 * `pymdownx.superfences` turns it into <pre class="sdga-mermaid"> here. The class is
 * deliberately not `mermaid`: Material's own loader fetches Mermaid from a CDN when it sees
 * that name, and this site loads its assets from its own origin only.
 *
 * Two things are re-drawn rather than drawn once: the theme toggle bakes colours into the SVG,
 * and instant navigation swaps the page body under a script that already ran. Both end in the
 * same `draw()`.
 */
(function () {
  "use strict";

  var SELECTOR = "pre.sdga-mermaid";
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

  function blocks() {
    return Array.prototype.slice.call(document.querySelectorAll(SELECTOR));
  }

  function draw() {
    if (!window.mermaid) return;
    var found = blocks();
    if (!found.length) return;
    found.forEach(function (block) {
      if (typeof block.dataset.sdgaSource !== "string") {
        // Mermaid replaces the contents of the <pre>, so the source is kept here for the
        // second draw after a scheme change.
        block.dataset.sdgaSource = block.textContent;
        return;
      }
      block.textContent = block.dataset.sdgaSource;
      block.removeAttribute("data-processed");
    });
    window.mermaid.initialize(config());
    window.mermaid.run({ nodes: found, suppressErrors: true }).catch(function () {
      // A diagram with a syntax error keeps its source text on the page rather than a blank
      // box. The docs build cannot see this, so the source stays visible on purpose.
    });
  }

  function watchScheme() {
    if (observer) observer.disconnect();
    if (!document.body) return;
    var current = scheme();
    observer = new MutationObserver(function () {
      if (scheme() === current) return;
      current = scheme();
      draw();
    });
    observer.observe(document.body, { attributes: true, attributeFilter: ["data-md-color-scheme"] });
  }

  function start() {
    watchScheme();
    draw();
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
