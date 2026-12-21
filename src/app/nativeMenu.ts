/** El menú de WebView2 (imprimir, copiar imagen…) no pinta nada aquí; en los campos de texto se queda para pegar. */
export function blockNativeMenu() {
  window.addEventListener('contextmenu', (event) => {
    const field = event.target instanceof Element && event.target.closest('input, textarea, [contenteditable="true"]');
    if (!field) event.preventDefault();
  });
}
