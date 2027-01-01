import { useEffect, useRef } from 'react';

// A GA measurement ID is public by design. Environment configuration can
// override this value for forks or future properties.
const id = import.meta.env.VITE_GA_MEASUREMENT_ID || 'G-V4G2FBSDMG';

const ensureAnalytics = () => {
  if (!id || typeof window === 'undefined' || ['localhost','127.0.0.1'].includes(window.location.hostname)) return null;

  if (!document.querySelector(`script[data-ga="${id}"]`)) {
    const script = document.createElement('script');
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtag/js?id=${id}`;
    script.dataset.ga = id;
    document.head.appendChild(script);
  }

  if (!window.gtag) {
    window.dataLayer = window.dataLayer || [];
    window.gtag = (...args) => window.dataLayer.push(args);
    window.gtag('js', new Date());
    window.gtag('config', id, { send_page_view: false });
  }

  return window.gtag;
};

export const track = (name, params = {}) => ensureAnalytics()?.('event', name, params);

// Manual views: turn off history-based views in this stream's enhanced measurement.
export default function Analytics({ page, title, paperId }) {
  const previous = useRef(null);
  useEffect(() => {
    if (!page || previous.current === page) return;
    previous.current = page;
    const context = { page_path: page, page_location: paperId ? new URL(page, window.location.origin).href : window.location.href,
      page_title: title + ' | ArXiv Research Desk' };
    track('page_view', context);
    if (paperId) track('paper_view', { ...context, paper_id: paperId, content_type: 'paper' });
  }, [page, title, paperId]);

  return null;
}
