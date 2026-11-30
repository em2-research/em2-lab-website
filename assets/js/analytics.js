// Public GA4 measurement ID; local previews do not send analytics.
(() => {
  if (!['www.em2-lab.com', 'em2-lab.com'].includes(location.hostname)) return;
  const measurementId = 'G-KY24T28DEH';
  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  gtag('js', new Date());
  gtag('config', measurementId);
  const script = document.createElement('script');
  script.async = true;
  script.src = 'https://www.googletagmanager.com/gtag/js?id=' + measurementId;
  document.head.append(script);
})();
