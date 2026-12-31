import React from 'react';

function AppleLogoSvg() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.81-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M15.96 6.32c.67-.81 1.12-1.94 1-3.07-.96.04-2.13.64-2.82 1.45-.61.7-.15 1.86-1.01 2.97 1.07.08 2.16-.54 2.83-1.35z" />
    </svg>
  );
}

function MacLaptopSvg() {
  return (
    <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="4" width="18" height="12" rx="2" />
      <path d="M2 19h20" />
    </svg>
  );
}

function GooglePlaySvg() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">
      <path fill="#4285F4" d="M3.6 2.3c-.36.38-.6.96-.6 1.72v15.96c0 .76.24 1.34.6 1.72l.1.08L12.6 12.9v-.2L3.7 2.22l-.1.08z" />
      <path fill="#34A853" d="M15.6 15.9l-3-3v-.2l3-3 .07.04 3.55 2.02c1.01.57 1.01 1.51 0 2.08l-3.55 2.02-.07.04z" />
      <path fill="#FBBC05" d="M15.67 15.86L12.6 12.8 3.6 21.8c.33.35.88.4 1.5.04l10.57-5.98z" />
      <path fill="#EA4335" d="M15.67 8.14L5.1 2.16c-.62-.35-1.17-.31-1.5.04l9 9 3.07-3.06z" />
    </svg>
  );
}

export default function PlatformHubFooter({ totalPapers = 0, scheduleHours = 6 }) {
  const year = new Date().getFullYear();

  return (
    <div id="download-hub" className="hdc-ecosystem-wrap">
      {/* ALL-IN-ONE PLATFORM HUB (HDC Company Standard) */}
      <section className="platform-hub-card" aria-labelledby="platform-hub-title">
        <div className="platform-hub-head">
          <div className="platform-hub-brand">
            <span className="wordmark-mark">A</span>
            <div>
              <p className="platform-hub-eyebrow">HDC COMPANY · ECOSYSTEM</p>
              <h2 id="platform-hub-title">ARXIV DESK PLATFORM HUB</h2>
            </div>
          </div>
          <p className="platform-hub-sub">
            웹에서 쌓이는 <strong>{totalPapers ? totalPapers.toLocaleString() : '1,900'}+편</strong>의 AI 연구 아카이브를 iPhone·iPad·Mac·Android 네이티브 앱에서 120Hz 속도와 오프라인 서재로 이어 읽으세요.
          </p>
        </div>

        <div className="platform-badge-grid">
          <a
            className="store-badge-card store-badge-apple"
            href="https://apps.apple.com/app/id6843999290"
            target="_blank"
            rel="noopener noreferrer"
          >
            <span className="store-badge-stripe stripe-yellow" aria-hidden="true" />
            <span className="store-badge-icon"><AppleLogoSvg /></span>
            <span className="store-badge-copy">
              <small>DOWNLOAD ON THE</small>
              <strong>App Store</strong>
              <em>iPhone &amp; iPad · SwiftUI Native</em>
            </span>
            <span className="store-status-pill pill-live">LIVE</span>
          </a>

          <a
            className="store-badge-card store-badge-macos"
            href="https://apps.apple.com/app/id6843999290"
            target="_blank"
            rel="noopener noreferrer"
          >
            <span className="store-badge-stripe stripe-indigo" aria-hidden="true" />
            <span className="store-badge-icon"><MacLaptopSvg /></span>
            <span className="store-badge-copy">
              <small>DOWNLOAD ON THE</small>
              <strong>Mac App Store</strong>
              <em>macOS · Native Split Reader</em>
            </span>
            <span className="store-status-pill pill-mac">NEW · MAC</span>
          </a>

          <a
            className="store-badge-card store-badge-android"
            href="https://play.google.com/store/apps/details?id=com.hundeok.arxivdesk"
            target="_blank"
            rel="noopener noreferrer"
          >
            <span className="store-badge-stripe stripe-green" aria-hidden="true" />
            <span className="store-badge-icon"><GooglePlaySvg /></span>
            <span className="store-badge-copy">
              <small>GET IT ON</small>
              <strong>Google Play</strong>
              <em>Android · Jetpack Compose Native</em>
            </span>
            <span className="store-status-pill pill-live">LIVE</span>
          </a>
        </div>

        <div className="platform-meta-box">
          <span><strong>Web · iOS · macOS · Android 100% Real-Time Sync</strong> · Auto-Updated Every {scheduleHours}h · Zero Tracking SDK · Free Forever</span>
          <span className="platform-meta-links">
            <a href="/briefing/">주간 에디토리얼 브리핑 ↗</a>
            <span>·</span>
            <a href="https://hdchq.com" target="_blank" rel="noopener noreferrer">HDC Company HQ ↗</a>
            <span>·</span>
            <a href="https://hdchq.com/apps/feedx" target="_blank" rel="noopener noreferrer">FeedX ↗</a>
            <span>·</span>
            <a href="https://hdchq.com/apps/zoomair" target="_blank" rel="noopener noreferrer">숨줌 ↗</a>
          </span>
        </div>
      </section>

      {/* HDC COMPANY PROFESSIONAL FOOTER */}
      <footer className="hdc-footer">
        <div className="hdc-footer-links">
          <a href="/">Home</a>
          <span>·</span>
          <a href="/briefing/">주간 브리핑</a>
          <span>·</span>
          <a href="/about/">운영 원칙</a>
          <span>·</span>
          <a href="/ai-policy/">AI·저작권 고지</a>
          <span>·</span>
          <a href="/privacy/">개인정보처리방침</a>
          <span>·</span>
          <a href="/contact/">문의·정정</a>
          <span>·</span>
          <a href="mailto:support@hdchq.com">support@hdchq.com</a>
          <span>·</span>
          <a href="https://hdchq.com" target="_blank" rel="noopener noreferrer">hdchq.com ↗</a>
        </div>
        <p className="hdc-footer-copy">
          © {year} HDC COMPANY · ARXIV RESEARCH DESK. ALL RIGHTS RESERVED.
        </p>
        <p className="hdc-footer-disclaimer">
          INDEPENDENT KOREAN AI RESEARCH ARCHIVE · OPEN ARXIV.ORG ATTRIBUTION · ZERO LOGIN &amp; ZERO AD TRACKING IN NATIVE APPS.
        </p>
      </footer>
    </div>
  );
}
