{{flutter_js}}
{{flutter_build_config}}

// Arranque de la aplicación web. El servidor publicado (hosting/nginx.conf)
// envía una política de seguridad de contenido (CSP) con un nonce distinto en
// cada carga, y lo escribe también en la etiqueta <script> de index.html.
// Aquí se lee ese nonce y se entrega a Flutter, que lo pone en los scripts y
// estilos que inserta: sin él, la CSP los bloquearía. En desarrollo no hay
// CSP y el valor no se usa.
//
// No se registra el service worker de Flutter (obsoleto): guardaría en caché
// index.html con un nonce viejo.
(function () {
  const script = document.currentScript;
  const nonce = script ? (script.nonce || script.getAttribute('nonce')) : null;
  _flutter.loader.load({
    nonce: nonce || undefined,
    config: { nonce: nonce || undefined },
  });
})();
