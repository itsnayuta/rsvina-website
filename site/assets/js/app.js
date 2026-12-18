'use strict';

document.documentElement.classList.add('js');

function setupNavigation() {
  const toggle = document.getElementById('mobileToggle');
  const nav = document.getElementById('navMenu');
  const drawer = matchMedia('(max-width: 1080px)');
  let activeMenu = null;

  function showMenu(item) {
    if (activeMenu === item) return;
    activeMenu?.querySelector('.nav-disclosure').setAttribute('aria-expanded', 'false');
    activeMenu = item;
    activeMenu?.querySelector('.nav-disclosure').setAttribute('aria-expanded', 'true');
  }

  function dismissMenu() {
    if (activeMenu?.contains(document.activeElement)) {
      activeMenu.querySelector('.nav-disclosure').focus();
    }
    showMenu(null);
  }

  for (const item of nav.querySelectorAll('.nav-item')) {
    const disclosure = item.querySelector('.nav-disclosure');
    item.addEventListener('pointerenter', (event) => {
      if (!drawer.matches && event.pointerType === 'mouse' &&
          !activeMenu?.querySelector('.nav-panel').contains(document.activeElement)) {
        showMenu(disclosure ? item : null);
      }
    });
    if (!disclosure) continue;

    const panel = item.querySelector('.nav-panel');
    let pinned = false;
    disclosure.addEventListener('click', (event) => {
      // A desktop hover previews the panel. The first click keeps it open.
      const preview = !drawer.matches && event.pointerType === 'mouse' && !pinned;
      pinned = activeMenu !== item || preview;
      showMenu(pinned ? item : null);
    });
    panel.querySelector('.nav-panel-close').addEventListener('click', dismissMenu);
    item.addEventListener('pointerleave', (event) => {
      pinned = false;
      if (!drawer.matches && event.pointerType === 'mouse' && activeMenu === item &&
          !panel.contains(document.activeElement)) showMenu(null);
    });
    item.addEventListener('focusout', (event) => {
      if (!drawer.matches && activeMenu === item && !item.contains(event.relatedTarget)) showMenu(null);
    });
  }

  function setOpen(open) {
    if (!open) showMenu(null);
    nav.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', String(open));
  }

  toggle.addEventListener('click', () => {
    const open = toggle.getAttribute('aria-expanded') === 'false';
    setOpen(open);
    if (open) nav.querySelector('a').focus({ preventScroll: true });
  });
  nav.addEventListener('click', (event) => {
    if (!event.defaultPrevented && event.target.closest('a')) setOpen(false);
  });
  document.addEventListener('click', (event) => {
    if (!nav.contains(event.target) && !toggle.contains(event.target)) setOpen(false);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    if (activeMenu) {
      dismissMenu();
    } else if (toggle.getAttribute('aria-expanded') === 'true') {
      setOpen(false);
      toggle.focus();
    }
  });
  drawer.addEventListener('change', () => setOpen(false));
}

function createFlagIcon(code) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('class', 'language-flag');
  svg.setAttribute('viewBox', '0 0 60 40');
  svg.setAttribute('width', '21');
  svg.setAttribute('height', '14');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');

  const add = (tag, attrs) => {
    const el = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    svg.appendChild(el);
  };

  if (code === 'en') {
    add('rect', { width: '60', height: '40', fill: '#012169' });
    add('path', { d: 'M0 0L60 40M60 0L0 40', stroke: '#ffffff', 'stroke-width': '8' });
    add('path', { d: 'M0 0L60 40M60 0L0 40', stroke: '#c8102e', 'stroke-width': '3.5' });
    add('path', { d: 'M30 0V40M0 20H60', stroke: '#ffffff', 'stroke-width': '12' });
    add('path', { d: 'M30 0V40M0 20H60', stroke: '#c8102e', 'stroke-width': '7' });
  } else {
    add('rect', { width: '60', height: '40', fill: '#da251d' });
    add('polygon', {
      points: '30,8 32.69,16.29 41.41,16.29 34.36,21.42 37.05,29.71 30,24.58 22.95,29.71 25.64,21.42 18.59,16.29 27.31,16.29',
      fill: '#ffff00'
    });
  }
  add('rect', { x: '1', y: '1', width: '58', height: '38', fill: 'none', stroke: 'var(--ink)', 'stroke-opacity': '0.22', 'stroke-width': '2' });
  return svg;
}

function setupLanguage() {
  const link = document.querySelector('.language[hreflang]');
  const target = new URL(link.href);
  function syncLink() {
    target.search = location.search;
    target.hash = location.hash;
    link.href = target.href;
  }
  syncLink();
  window.addEventListener('hashchange', syncLink);
  link.prepend(createFlagIcon(link.hreflang));
}

function setupDocumentRequest() {
  const email = document.getElementById('sales-email');
  const grade = new URLSearchParams(location.search).get('grade');
  if (!email || !/^RS[3-7]0$/.test(grade)) return;

  const english = document.documentElement.lang === 'en';
  const subject = english ? 'Technical documents for ' + grade : 'Yêu cầu hồ sơ kỹ thuật ' + grade;
  email.href += '?subject=' + encodeURIComponent(subject);
  document.querySelector('.contact-intro').textContent = english
    ? 'Call or email us for the ' + grade + ' technical data sheet (TDS) and batch certificate of analysis (COA).'
    : 'Gọi điện hoặc gửi email để nhận tài liệu kỹ thuật (TDS) và phiếu kiểm nghiệm theo lô (COA) của ' + grade + '.';
}

function setupContactShortcuts() {
  const channels = [
    { name: 'Gmail', icon: 'email', url: 'https://mail.google.com/mail/?view=cm&fs=1&to=contact%40rsvina.com' },
    { name: 'LinkedIn', icon: 'linkedin', url: 'https://www.linkedin.com/in/nguyen-long-9b0780271/' },
    { name: 'WhatsApp', icon: 'whatsapp', url: 'https://wa.me/84912701775' },
    { name: 'Facebook', icon: 'facebook', url: 'https://www.facebook.com/itsnayuta' }
  ];

  const shortcuts = document.createElement('details');
  shortcuts.className = 'contact-shortcuts';
  shortcuts.setAttribute('aria-label', channels.map(({ name }) => name).join(', '));
  const label = document.documentElement.lang === 'en' ? 'Contact channels' : 'Kênh liên hệ';
  shortcuts.innerHTML = `<summary aria-label="${label}">
    <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><use href="/assets/images/contact-icons.svg#email"></use></svg>
  </summary><div class="contact-channels"></div>`;
  const channelsList = shortcuts.querySelector('.contact-channels');

  for (const { name, icon, url } of channels) {
    const shortcut = document.createElement('a');
    shortcut.className = 'contact-shortcut';
    shortcut.dataset.channel = icon;
    shortcut.setAttribute('aria-label', name);
    shortcut.href = url;
    shortcut.target = '_blank';
    shortcut.rel = 'noopener noreferrer';
    shortcut.innerHTML = `<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><use href="/assets/images/contact-icons.svg#${icon}"></use></svg>`;
    const caption = document.createElement('span');
    caption.className = 'contact-label';
    caption.setAttribute('aria-hidden', 'true');
    caption.textContent = name;
    shortcut.append(caption);
    channelsList.append(shortcut);
  }

  const mobile = matchMedia('(max-width: 960px)');
  const adjust = () => {
    shortcuts.open = !mobile.matches;
    if (mobile.matches) document.getElementById('mobileToggle').before(shortcuts);
    else document.body.append(shortcuts);
  };
  mobile.addEventListener('change', adjust);
  document.addEventListener('click', (event) => {
    if (mobile.matches && !shortcuts.contains(event.target)) shortcuts.open = false;
  });
  shortcuts.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && mobile.matches && shortcuts.open) {
      shortcuts.open = false;
      shortcuts.querySelector('summary').focus();
    }
  });
  adjust();
}

function setupMotion() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;

  const observer = new IntersectionObserver((entries) => {
    let delay = 0;
    for (const { target, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      observer.unobserve(target);
      target.style.setProperty('--reveal-delay', Math.min(delay, 180) + 'ms');
      target.classList.add('is-revealed');
      delay += 65;
    }
  }, { threshold: .13 });
  document.querySelectorAll('[data-reveal]').forEach((element) => observer.observe(element));
}

setupNavigation();
setupContactShortcuts();
setupLanguage();
setupDocumentRequest();
setupMotion();

