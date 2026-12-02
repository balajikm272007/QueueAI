/* ============================================================
   QueueAI – script.js
   Connected to Flask backend routes (/login, /register,
   /dashboard, and /api/queue-status).
   ============================================================ */

/* ------------------------------------------------------------
1. GRAB ALL ELEMENTS WE NEED
   ------------------------------------------------------------ */
const navbar        = document.getElementById('navbar');
const hamburgerBtn  = document.getElementById('hamburgerBtn');
const navLinks      = document.getElementById('navLinks');
const toast         = document.getElementById('toast');

const loginBtn         = document.getElementById('loginBtn');
const registerBtn      = document.getElementById('registerBtn');
const generateTokenBtn = document.getElementById('generateTokenBtn');
const learnMoreBtn     = document.getElementById('learnMoreBtn');
const seePredictionBtn = document.getElementById('seePredictionBtn');


/* ------------------------------------------------------------
2. TOAST NOTIFICATION HELPER
   Shows the #toast element for a few seconds, then hides it.
   ------------------------------------------------------------ */
let toastTimer;

function showToast(message) {
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add('show');

  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.classList.remove('show');
  }, 3000);
}


/* ------------------------------------------------------------
3. MOBILE NAVIGATION (HAMBURGER MENU)
   ------------------------------------------------------------ */
if (hamburgerBtn && navLinks) {
  hamburgerBtn.addEventListener('click', () => {
    navLinks.classList.toggle('open');

    const icon = hamburgerBtn.querySelector('i');
    if (icon) {
      icon.classList.toggle('fa-bars', !navLinks.classList.contains('open'));
      icon.classList.toggle('fa-times', navLinks.classList.contains('open'));
    }
  });

  navLinks.querySelectorAll('.nav-link').forEach((link) => {
    link.addEventListener('click', () => {
      navLinks.classList.remove('open');

      const icon = hamburgerBtn.querySelector('i');
      if (icon) {
        icon.classList.remove('fa-times');
        icon.classList.add('fa-bars');
      }
    });
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      navLinks.classList.remove('open');

      const icon = hamburgerBtn.querySelector('i');
      if (icon) {
        icon.classList.remove('fa-times');
        icon.classList.add('fa-bars');
      }
    }
  });
}


/* ------------------------------------------------------------
4. SMOOTH SCROLLING FOR ALL IN-PAGE LINKS
   ------------------------------------------------------------ */
document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
  anchor.addEventListener('click', function (event) {
    const targetId = this.getAttribute('href');
    if (!targetId || targetId === '#') return;

    const target = document.querySelector(targetId);
    if (target) {
      event.preventDefault();
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  });
});


/* ------------------------------------------------------------
5. NAVBAR BACKGROUND ON SCROLL
   ------------------------------------------------------------ */
if (navbar) {
  window.addEventListener('scroll', () => {
    if (window.scrollY > 30) {
      navbar.classList.add('scrolled');
    } else {
      navbar.classList.remove('scrolled');
    }
  });
}


/* ------------------------------------------------------------
6. HIGHLIGHT THE ACTIVE NAV LINK WHILE SCROLLING
   ------------------------------------------------------------ */
const sections = document.querySelectorAll('section[id], footer[id]');
const navItems = document.querySelectorAll('.nav-link');

if (sections.length > 0 && navItems.length > 0) {
  window.addEventListener('scroll', () => {
    let currentId = '';

    sections.forEach((section) => {
      const sectionTop = section.offsetTop - 120;
      if (window.scrollY >= sectionTop) {
        currentId = section.getAttribute('id');
      }
    });

    navItems.forEach((link) => {
      link.classList.toggle(
        'active',
        link.getAttribute('href') === '#' + currentId
      );
    });
  });
}


/* ------------------------------------------------------------
7. BACKEND NAVIGATION & LIVE AI PREDICTION EVENTS
   ------------------------------------------------------------ */

// ---- Login ----
if (loginBtn) {
  loginBtn.addEventListener('click', () => {
    window.location.href = '/login';
  });
}

// ---- Register ----
if (registerBtn) {
  registerBtn.addEventListener('click', () => {
    window.location.href = '/register';
  });
}

// ---- How it works (scroll to About/AI section) ----
if (learnMoreBtn) {
  learnMoreBtn.addEventListener('click', () => {
    const aboutSection = document.getElementById('about');
    if (aboutSection) {
      aboutSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    showToast('🤖 Scroll down to see how the AI predicts waiting time.');
  });
}

// ---- See live AI prediction from Flask API ----
if (seePredictionBtn) {
  seePredictionBtn.addEventListener('click', async () => {
    try {
      const response = await fetch('/api/queue-status');
      const data = await response.json();
      showToast(
        `🤖 AI prediction: ~${data.estimated_wait_minutes} min wait (${data.waiting_count} in queue).`
      );
    } catch (error) {
      showToast('⚠️ Could not reach QueueAI server.');
    }
  });
}

// ---- Generate Token (goes to user dashboard / login) ----
if (generateTokenBtn) {
  generateTokenBtn.addEventListener('click', () => {
    window.location.href = '/dashboard';
  });
}


/* ------------------------------------------------------------
8. SYNC LIVE QUEUE PREVIEW CARD WITH FLASK API
   Updates the homepage queue stats from /api/queue-status
   ------------------------------------------------------------ */
async function syncLiveQueuePreview() {
  const statValues = document.querySelectorAll('.live-body .queue-stat strong');
  if (statValues.length < 4) return;

  try {
    const response = await fetch('/api/queue-status');
    const data = await response.json();

    statValues[0].textContent = data.now_serving ? '#' + data.now_serving : 'None';
    statValues[2].textContent = data.estimated_wait_minutes + ' min';
    statValues[3].textContent = data.waiting_count;
  } catch (error) {
    // Keep default placeholder text if offline
  }
}

syncLiveQueuePreview();