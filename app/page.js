// Lo que Streamlit no deja declarar desde Python: idioma y nombres para lectores de pantalla
(() => {
  document.documentElement.lang = "es";
  if (window.pageNames) return;
  window.pageNames = true;
  // El nombre del botón empieza por lo que se lee en pantalla: así responde a "Menú" por voz
  const names = {
    "Expand sidebar": "Menú, abrir las páginas",
    "Collapse sidebar": "Cerrar el menú",
    "App pages": "Páginas",
  };
  const fix = () => {
    for (const element of document.querySelectorAll("[aria-label]")) {
      const name = names[element.getAttribute("aria-label")];
      if (name) element.setAttribute("aria-label", name);
    }
    // Cada gráfica se llama como el título que tiene encima
    const headings = [...document.querySelectorAll("h1, h2, h3")];
    for (const plot of document.querySelectorAll(".js-plotly-plot")) {
      const above = headings.filter((h) => h.compareDocumentPosition(plot) & Node.DOCUMENT_POSITION_FOLLOWING).at(-1);
      plot.setAttribute("role", "img");
      plot.setAttribute("aria-label", `Gráfica: ${above?.textContent ?? document.title}`);
    }
  };
  let waiting = false;
  new MutationObserver(() => {
    if (waiting) return;
    waiting = true;
    requestAnimationFrame(() => { waiting = false; fix(); });
  }).observe(document.body, { childList: true, subtree: true });
  fix();
})();
