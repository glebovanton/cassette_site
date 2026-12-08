/* Shared integrations for SPA and static pages. No tracking identifiers are secrets. */
(function () {
  'use strict';
  var w = window;
  var d = document;
  if (!w.fbq) {
    var pixel = w.fbq = function () {
      if (pixel.callMethod) pixel.callMethod.apply(pixel, arguments);
      else pixel.queue.push(arguments);
    };
    if (!w._fbq) w._fbq = pixel;
    pixel.push = pixel;
    pixel.loaded = true;
    pixel.version = '2.0';
    pixel.queue = [];
    var script = d.createElement('script');
    script.async = true;
    script.src = 'https://connect.facebook.net/en_US/fbevents.js';
    d.head.appendChild(script);
    pixel('init', '418803059312745');
    pixel('track', 'PageView');
  }
  w.$crisp = w.$crisp || [];
  w.CRISP_WEBSITE_ID = '70e1c004-ec0d-43e4-9ff0-8e1b24599836';
  var started = false;
  function loadChat() {
    if (started) return;
    started = true;
    var chat = d.createElement('script');
    chat.src = 'https://client.crisp.chat/l.js';
    chat.async = true;
    d.head.appendChild(chat);
  }
  function scheduleChat() {
    if ('requestIdleCallback' in w) w.requestIdleCallback(loadChat, { timeout: 1500 });
    else w.setTimeout(loadChat, 0);
  }
  if (d.readyState === 'complete') scheduleChat();
  else w.addEventListener('load', scheduleChat, { once: true });
  w.setTimeout(loadChat, 5000);
}());
