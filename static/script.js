/* ============================================================
   QueueAI – script.js
   Beginner-friendly JavaScript for the QueueAI homepage.
   Handles: mobile menu, toasts, smooth scrolling, active
   nav links, navbar scroll effect, and a demo token generator.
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
  toast.textContent = message;
  toast.classList.add('show');

  // Reset the timer each time a new toast is shown
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.classList.remove('show');
  }, 3000);
}


/* ------------------------------------------------------------
   3. MOBILE NAVIGATION (HAMBURGER MENU)
   ------------------------------------------------------------ */

// Toggle the menu open/closed and swap the icon
hamburgerBtn.addEventListener('click', () => {
  navLinks.classList.toggle('open');

  const icon = hamburgerBtn.querySelector('i');
  if (navLinks.classList.contains('open')) {
    icon.classList.remove('fa-bars');
    icon.classList.add('fa-times');
  } else {
    icon.classList.remove('fa-times');
    icon.classList.add('fa-bars');
  }
});

// Close the mobile menu when a nav link is clicked
navLinks.querySelectorAll('.nav-link').forEach((link) => {
  link.addEventListener('click', () => {
    navLinks.classList.remove('open');

    const icon = hamburgerBtn.querySelector('i');
    icon.classList.remove('fa-times');
    icon.classList.add('fa-bars');
  });
});

// Close the mobile menu when the Escape key is pressed
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    navLinks.classList.remove('open');

    const icon = hamburgerBtn.querySelector('i');
    icon.classList.remove('fa-times');
    icon.classList.add('fa-bars');
  }
});


/* ------------------------------------------------------------
   4. SMOOTH SCROLLING FOR ALL IN-PAGE LINKS
   Works for every <a href="#section"> on the page.
   ------------------------------------------------------------ */
document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
  anchor.addEventListener('click', function (event) {
    const targetId = this.getAttribute('href');

    // Ignore empty or bare "#" links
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
window.addEventListener('scroll', () => {
  if (window.scrollY > 30) {
    navbar.classList.add('scrolled');
  } else {
    navbar.classList.remove('scrolled');
  }
});


/* ------------------------------------------------------------
   6. HIGHLIGHT THE ACTIVE NAV LINK WHILE SCROLLING
   ------------------------------------------------------------ */
const sections = document.querySelectorAll('section[id], footer[id]');
const navItems = document.querySelectorAll('.nav-link');

window.addEventListener('scroll', () => {
  let currentId = '';

  sections.forEach((section) => {
    const sectionTop = section.offsetTop - 120; // offset for fixed navbar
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


/* ------------------------------------------------------------
   7. BUTTON CLICK EVENTS
   ------------------------------------------------------------ */

// ---- Login ----
loginBtn.addEventListener('click', () => {
  showToast('🔐 Login page coming soon — this is a demo.');
});

// ---- Register ----
registerBtn.addEventListener('click', () => {
  showToast('📝 Registration will be available soon.');
});

// ---- How it works (scroll to About/AI section) ----
learnMoreBtn.addEventListener('click', () => {
  const aboutSection = document.getElementById('about');
  if (aboutSection) {
    aboutSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  showToast('🤖 Scroll down to see how the AI predicts waiting time.');
});

// ---- See live prediction ----
seePredictionBtn.addEventListener('click', () => {
  const demoWait = Math.floor(Math.random() * 5) + 4; // 4–8 minutes
  showToast(
    `🤖 AI prediction: current wait is about ${demoWait} minutes (98% confidence).`
  );
});


/* ------------------------------------------------------------
   8. DEMO TOKEN GENERATOR
   Creates a token number like "A-106" and a demo wait time,
   then shows a toast and updates the live queue card (if present).
   ------------------------------------------------------------ */
let lastTokenNumber = 105; // matches the preview tokens in your HTML

function generateDemoToken() {
  // Increase the token number
  lastTokenNumber += 1;
  const tokenNumber = 'A-' + lastTokenNumber;

  // Random estimated wait between 3 and 10 minutes
  const waitMinutes = Math.floor(Math.random() * 8) + 3;

  // Random number of people ahead (1–5)
  const peopleAhead = Math.floor(Math.random() * 5) + 1;

  // Show a friendly toast with the generated token details
  showToast(
    `🎫 Token ${tokenNumber} generated! Estimated wait: ~${waitMinutes} min.`
  );

  // Update the live queue preview values (text only, no HTML changes)
  const statValues = document.querySelectorAll('.live-body .queue-stat strong');
  if (statValues.length >= 4) {
    statValues[1].textContent = tokenNumber;          // "Your token"
    statValues[2].textContent = waitMinutes + ' min'; // "Estimated wait"
    statValues[3].textContent = peopleAhead;          // "People ahead"
  }
}

generateTokenBtn.addEventListener('click', generateDemoToken);